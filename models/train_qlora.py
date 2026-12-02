#!/usr/bin/env python3
"""
Model 2: QLoRA parameter-efficient fine-tune.  [Linear 298-54, owner: Sarvesh]

The course requires the first of four models to be trained, fine-tuned or adapted by the
team. A prompted zero-shot backbone does not satisfy that, so this is the deliverable that
Team Meeting 2 checks.

The recipe is not a free choice -- it was fixed in the technology survey before any result
existed, and M2 vs M3 later has to isolate vocabulary and continued pretraining, which only
works if M2's recipe is held constant:

  rank 32, alpha 64, dropout 0.05
  ALL linear projections (q,k,v,o + gate,up,down), not attention-only
  LR 2e-4, cosine schedule, 3% warmup, 2-3 epochs, effective batch 32-64
  bf16, gradient checkpointing, 4-bit NF4 base with double quantisation
  loss masked to completion tokens only

Two of those are the ones people get wrong. Targeting attention-only underperforms and is
the common mistake. Computing loss over the prompt as well as the completion teaches the
model to generate the instruction back, which quietly costs a point or two of chrF++.

Usage
-----
  python models/train_qlora.py \
      --train data/processed/hinge/train.tsv \
      --out out/m2-seed13 --seed 13

  # smoke test on 64 examples and 10 steps before committing a GPU to the full run
  python models/train_qlora.py --train data/processed/hinge/train.tsv \
      --out /tmp/smoke --limit 64 --max-steps 10

Then generate and score with the existing tools:

  python models/generate_zeroshot.py --src data/test.en.txt --out out/m2.s13.txt \
      --adapter out/m2-seed13 --seed 13
  python evaluation/run_eval.py --hyp out/m2.s13.txt --ref-jsonl data/sft/hinge/test_references.jsonl \
      --system "Model 2 QLoRA"
  # --ref-jsonl carries the English sources the primary (chrF++_hi) needs

RUN ON A GPU 11 November 2026: Tesla T4, bitsandbytes 0.50.2, nf4-double, fp16,
30 steps on a 0.5B stand-in, status ok -- runs/20261111T205200Z_model2-qlora_seed13.json.
That was a smoke profile, so its loss is not a result; what it establishes is that this
file runs. The CPU paths (argument handling, data loading, prompt assembly and
label masking) are covered by tests/test_train_qlora.py.

Still unverified at full scale: the 7B base, a full epoch, and more than one seed. The
T4 smoke ran 30 steps on 256 examples, so it proves the path works, not that the recipe
converges. Run the smoke profile first on any new machine.
"""

import argparse
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SYSTEM_PROMPT = (
    "You translate English into Hinglish: Hindi written in Roman script, mixed "
    "naturally with English words the way bilingual speakers actually write on "
    "messaging apps. Do not use Devanagari. Do not translate into formal Hindi. "
    "Output only the Hinglish sentence, nothing else."
)

# The adapter targets every linear projection, not just attention. Attention-only
# adapters underperform on generation and the difference is large enough to confound
# the M2 vs M3 comparison this arm exists to support.
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj",
                  "gate_proj", "up_proj", "down_proj"]

# Named presets rather than a free-text list: an ablation arm should be a word in a
# run record, comparable across runs, and not a list someone retyped with o_proj
# missing. "all" is the M2 reference. "attention" is the arm that tests whether the
# MLP projections were worth adapting at all.
MODULE_PRESETS = {
    "all": TARGET_MODULES,
    "attention": ["q_proj", "k_proj", "v_proj", "o_proj"],
    "mlp": ["gate_proj", "up_proj", "down_proj"],
    "qv": ["q_proj", "v_proj"],          # the original LoRA paper's choice
}


def read_pairs(path, src_col=0, tgt_col=1, limit=None):
    """TSV of (english, hinglish). Extra columns are ignored."""
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.rstrip("\n").split("\t")
        if len(parts) <= max(src_col, tgt_col):
            continue
        src, tgt = parts[src_col].strip(), parts[tgt_col].strip()
        if src and tgt:
            rows.append((src, tgt))
    if not rows:
        sys.exit("no usable (source, target) pairs in {}".format(path))
    # A header row survives the checks above, so drop it by name rather than by position.
    if rows and rows[0][0].lower() in ("english", "source_en", "english_source"):
        rows = rows[1:]
    return rows[:limit] if limit else rows


def build_example(tokenizer, src, tgt, max_len, loss_on="completion"):
    """One training example, with the loss masked to `loss_on`.

    The prompt is rendered through the model's own chat template so training and
    generation see the same framing; `generate_zeroshot.py` builds its prompt the same
    way.

    loss_on="completion" labels everything before the assistant's turn -100, so no
    loss is taken on it -- otherwise the model learns to reproduce the instruction.
    That is what M2 trained with. loss_on="full" takes the loss over prompt and
    completion alike, which is the cheaper thing many SFT scripts do by default; it
    exists here so the ablation can measure what that default costs rather than
    asserting it.
    """
    if loss_on not in ("completion", "full"):
        raise ValueError("loss_on must be 'completion' or 'full', not {!r}".format(loss_on))
    prompt = tokenizer.apply_chat_template(
        [{"role": "system", "content": SYSTEM_PROMPT},
         {"role": "user", "content": src}],
        tokenize=False, add_generation_prompt=True,
    )
    prompt_ids = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    target_ids = tokenizer(tgt, add_special_tokens=False)["input_ids"]
    if tokenizer.eos_token_id is not None:
        target_ids = target_ids + [tokenizer.eos_token_id]

    input_ids = prompt_ids + target_ids
    labels = (list(input_ids) if loss_on == "full"
              else [-100] * len(prompt_ids) + list(target_ids))

    # Truncate from the left so the completion always survives; a right truncation would
    # drop the very tokens the loss is computed on.
    if len(input_ids) > max_len:
        input_ids = input_ids[-max_len:]
        labels = labels[-max_len:]
    return {"input_ids": input_ids, "labels": labels}


class Collator:
    """Pads a batch and keeps -100 in the label padding so it stays masked."""

    def __init__(self, pad_id):
        self.pad_id = pad_id

    def __call__(self, features):
        import torch
        width = max(len(f["input_ids"]) for f in features)
        input_ids, labels, attention = [], [], []
        for f in features:
            gap = width - len(f["input_ids"])
            input_ids.append(f["input_ids"] + [self.pad_id] * gap)
            labels.append(f["labels"] + [-100] * gap)
            attention.append([1] * len(f["input_ids"]) + [0] * gap)
        return {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
            "attention_mask": torch.tensor(attention, dtype=torch.long),
        }


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", required=True, help="training split, TSV")
    ap.add_argument("--out", required=True, help="where the adapter is written")
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--seed", type=int, default=13, help="one of 13, 42, 1337")
    ap.add_argument("--epochs", type=float, default=3.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--alpha", type=int, default=64)
    ap.add_argument("--dropout", type=float, default=0.05)
    ap.add_argument("--batch-size", type=int, default=4, help="per device")
    ap.add_argument("--grad-accum", type=int, default=8,
                    help="effective batch = batch-size x grad-accum; keep it in 32-64")
    ap.add_argument("--max-len", type=int, default=512)
    ap.add_argument("--src-col", type=int, default=0)
    ap.add_argument("--tgt-col", type=int, default=1)
    ap.add_argument("--limit", type=int, help="first N examples only (smoke test)")
    ap.add_argument("--max-steps", type=int, help="stop after N steps (smoke test)")
    ap.add_argument("--no-4bit", action="store_true",
                    help="bf16 base instead of 4-bit NF4; needs far more memory")
    ap.add_argument("--save-steps", type=int, default=0,
                    help="write a resumable checkpoint every N optimiser steps. "
                         "0 disables it. A full epoch on a hosted T4 runs for hours "
                         "and the session is cut before then, so a long run without "
                         "this loses everything it did.")
    ap.add_argument("--keep-checkpoints", type=int, default=2,
                    help="how many checkpoints to retain (disk, not quality)")
    ap.add_argument("--resume", action="store_true",
                    help="continue from the newest checkpoint in --out if one exists")
    ap.add_argument("--dev", help="validation split TSV. Without it nothing defends the "
                                  "checkpoint this run ships: training loss falls whether "
                                  "or not the model is still generalising")
    ap.add_argument("--eval-steps", type=int, default=0,
                    help="evaluate every N optimiser steps (needs --dev). 0 disables")
    ap.add_argument("--load-best", action="store_true",
                    help="ship the checkpoint with the lowest validation loss rather than "
                         "the last one. Needs --dev and --eval-steps")
    ap.add_argument("--target-modules", default="all", choices=sorted(MODULE_PRESETS),
                    help="which linear projections the adapter touches. 'all' is the M2 "
                         "reference; the others exist for the ablation")
    ap.add_argument("--loss-on", default="completion", choices=("completion", "full"),
                    help="'completion' masks the prompt out of the loss (M2's setting); "
                         "'full' takes the loss over the prompt too")
    ap.add_argument("--arm", help="ablation arm name, recorded in the run record and used "
                                  "as the run name so arms do not overwrite each other")
    ap.add_argument("--dev-limit", type=int, default=400,
                    help="cap the validation set; the full dev split costs more than it "
                         "adds at this scale")
    args = ap.parse_args()

    # Argument contradictions are caught here, before the 15 GB download and the
    # model load. Checking them after would mean waiting minutes to be told the
    # command was wrong.
    if args.load_best and not args.dev:
        sys.exit("--load-best needs --dev: there is no validation loss to select on")
    if args.load_best and not args.eval_steps:
        sys.exit("--load-best needs --eval-steps: nothing is evaluated to select from")
    if args.eval_steps and not args.dev:
        sys.exit("--eval-steps needs --dev: there is no validation set to evaluate")

    effective = args.batch_size * args.grad_accum
    if not 16 <= effective <= 128:
        print("warning: effective batch {} is outside the 32-64 the recipe fixes; "
              "M2 vs M3 only isolates vocabulary if this is held constant"
              .format(effective), file=sys.stderr)

    sys.path.insert(0, str(REPO_ROOT / "common"))
    try:
        from repro import set_seed, RunLogger
    except ImportError:
        sys.exit("common/repro.py must be importable")
    set_seed(args.seed)

    try:
        import torch
        from transformers import (AutoModelForCausalLM, AutoTokenizer,
                                  BitsAndBytesConfig, Trainer, TrainingArguments)
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    except ImportError as exc:
        sys.exit("missing dependency: {}\npip install -r requirements.txt".format(exc))

    pairs = read_pairs(args.train, args.src_col, args.tgt_col, args.limit)
    print("training pairs: {:,}".format(len(pairs)))

    tok = AutoTokenizer.from_pretrained(args.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    # Precision is chosen from the card, not assumed. bf16 needs Ampere or newer
    # (compute capability 8.0+); a T4 is Turing and TrainingArguments rejects bf16=True
    # on it outright, which is a failure three minutes into a run that has already
    # downloaded the weights.
    has_cuda = torch.cuda.is_available()
    # is_bf16_supported() counts EMULATED bf16 by default, so a T4 answers True and then
    # trains through a slow software path. Ask for native support only; Turing falls back
    # to fp16, which it does have silicon for.
    if has_cuda:
        try:
            native_bf16 = torch.cuda.is_bf16_supported(including_emulation=False)
        except TypeError:                      # torch too old for the keyword
            native_bf16 = torch.cuda.get_device_capability()[0] >= 8
    else:
        native_bf16 = False
    use_bf16 = has_cuda and native_bf16
    use_fp16 = has_cuda and not use_bf16
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16
    if has_cuda:
        cap = torch.cuda.get_device_capability()
        print("precision: {} on {} (sm_{}{})".format(
            "bf16" if use_bf16 else "fp16", torch.cuda.get_device_name(0), cap[0], cap[1]))
    else:
        print("precision: fp32 (no CUDA) -- this is a code-path check, not a real run")

    quant = None if args.no_4bit else BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=compute_dtype,
    )

    modules = MODULE_PRESETS[args.target_modules]

    cfg = {
        "model": args.model, "seed": args.seed, "rank": args.rank, "alpha": args.alpha,
        "dropout": args.dropout, "lr": args.lr, "epochs": args.epochs,
        "effective_batch": effective, "max_len": args.max_len,
        "quantisation": "unquantised" if args.no_4bit else "nf4-double",
        "precision": "bf16" if use_bf16 else ("fp16" if use_fp16 else "fp32"),
        "target_modules": modules, "target_preset": args.target_modules,
        "loss_on": args.loss_on, "arm": args.arm or "reference",
        "n_train": len(pairs),
    }

    # Arms are separate runs. Sharing one name would leave the ablation table unable to
    # say which record produced which row.
    run_name = "m2-ablation-" + args.arm if args.arm else "model2-qlora"

    with RunLogger(run_name, seed=args.seed, config=cfg) as run:
        t0 = time.time()
        print("loading {} ...".format(args.model))
        model = AutoModelForCausalLM.from_pretrained(
            args.model, quantization_config=quant,
            torch_dtype=compute_dtype if has_cuda else torch.float32,
            device_map="auto" if has_cuda else None)
        model.config.use_cache = False          # incompatible with gradient checkpointing

        if not args.no_4bit:
            model = prepare_model_for_kbit_training(
                model, use_gradient_checkpointing=True)
        else:
            # Gradient checkpointing severs the backward graph when the base is frozen:
            # the inputs to each checkpointed block do not require grad, so autograd has
            # nothing to walk back through and raises "element 0 of tensors does not
            # require grad". prepare_model_for_kbit_training does this for the quantised
            # path; the unquantised fallback has to do it itself.
            model.enable_input_require_grads()

        model = get_peft_model(model, LoraConfig(
            r=args.rank, lora_alpha=args.alpha, lora_dropout=args.dropout,
            target_modules=modules, bias="none", task_type="CAUSAL_LM"))
        trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
        total = sum(p.numel() for p in model.parameters())
        print("trainable {:,} of {:,} parameters ({:.3%})"
              .format(trainable, total, trainable / total))
        run.log_metric("trainable_parameters", trainable)

        dataset = [build_example(tok, s, t, args.max_len, args.loss_on) for s, t in pairs]
        masked = sum(1 for d in dataset if all(x == -100 for x in d["labels"]))
        if masked:
            sys.exit("{} examples have no unmasked label after truncation -- raise "
                     "--max-len".format(masked))

        eval_dataset = None
        if args.dev:
            dev_pairs = read_pairs(args.dev, args.src_col, args.tgt_col, args.dev_limit)
            # The dev examples are masked the same way as training, or eval_loss would
            # not be comparable with train_loss within the same run.
            eval_dataset = [build_example(tok, s, t, args.max_len, args.loss_on)
                            for s, t in dev_pairs]
            print("validation: {:,} examples from {}".format(len(eval_dataset), args.dev))
            cfg["dev"] = args.dev
            cfg["n_dev"] = len(eval_dataset)


        targs = TrainingArguments(
            output_dir=args.out,
            per_device_train_batch_size=args.batch_size,
            gradient_accumulation_steps=args.grad_accum,
            num_train_epochs=args.epochs,
            max_steps=args.max_steps if args.max_steps else -1,
            learning_rate=args.lr,
            lr_scheduler_type="cosine",
            warmup_ratio=0.03,
            bf16=use_bf16,
            fp16=use_fp16,
            gradient_checkpointing=True,
            logging_steps=10,
            # Evaluation is off unless asked for, so existing commands behave
            # identically. With --dev and --eval-steps the run gains a validation
            # curve, which is what lets anyone say the shipped checkpoint is the
            # right one rather than merely the last one.
            eval_strategy=("steps" if (eval_dataset and args.eval_steps) else "no"),
            eval_steps=args.eval_steps or None,
            per_device_eval_batch_size=max(1, args.batch_size),
            load_best_model_at_end=bool(args.load_best and eval_dataset and args.eval_steps),
            metric_for_best_model="eval_loss",
            greater_is_better=False,
            # A checkpoint every --save-steps, so a severed Colab session costs
            # minutes rather than the whole run. Default 0 keeps the old
            # behaviour for short runs, where checkpointing is only overhead.
            # load_best_model_at_end requires save_strategy to match eval_strategy
            # and the step counts to be compatible, so --load-best forces saving
            # on the evaluation cadence rather than failing inside Trainer.
            save_strategy=("steps" if (args.save_steps or args.load_best) else "no"),
            save_steps=(args.eval_steps if args.load_best else (args.save_steps or 500)),
            save_total_limit=args.keep_checkpoints,
            report_to=[],
            seed=args.seed,
            data_seed=args.seed,
        )
        trainer = Trainer(model=model, args=targs, train_dataset=dataset,
                          eval_dataset=eval_dataset,
                          data_collator=Collator(tok.pad_token_id))

        # Resuming is opt-in and reported. A silent resume onto a checkpoint
        # written by a *different* recipe would produce a number nobody could
        # account for, so the checkpoint is named in stdout and in the run record.
        resume_from = None
        if args.resume:
            ckpts = sorted(Path(args.out).glob("checkpoint-*"),
                           key=lambda q: int(q.name.split("-")[1]))
            if ckpts:
                resume_from = str(ckpts[-1])
                print("resuming from {}".format(resume_from))
                run.log_metric("resumed_from_step", int(ckpts[-1].name.split("-")[1]))
            else:
                print("--resume given but no checkpoint in {}; starting fresh"
                      .format(args.out))
        result = trainer.train(resume_from_checkpoint=resume_from)

        # The loss curve. Trainer keeps it in state.log_history and then it is
        # discarded when the process exits; the 11 November A100 runs recorded
        # only a final train_loss, so the run that produced the reported result
        # has no curve at all and Team Meeting slide 6 had to use a superseded
        # one. Writing it beside the adapter costs nothing and stops that
        # recurring.
        curve = [{k: v for k, v in e.items()
                  if k in ("step", "epoch", "loss", "eval_loss", "learning_rate")}
                 for e in trainer.state.log_history]
        train_curve = [(e["step"], e["loss"]) for e in curve if "loss" in e]
        val_curve = [(e["step"], e["eval_loss"]) for e in curve if "eval_loss" in e]
        Path(args.out).mkdir(parents=True, exist_ok=True)
        (Path(args.out) / "loss_curve.json").write_text(
            json.dumps({"log_history": curve}, indent=2), encoding="utf-8")
        run.log_metric("train_curve", [{"step": s_, "loss": l} for s_, l in train_curve])
        if val_curve:
            run.log_metric("val_curve", [{"step": s_, "loss": l} for s_, l in val_curve])
            best_step, best_loss = min(val_curve, key=lambda t: t[1])
            last_step, last_loss = val_curve[-1]
            run.log_metric("best_val_loss", best_loss)
            run.log_metric("best_val_step", best_step)
            run.log_metric("shipped_best_checkpoint", bool(args.load_best))
            print("\nvalidation: best {:.4f} at step {}, last {:.4f} at step {}".format(
                best_loss, best_step, last_loss, last_step))
            if last_loss > best_loss * 1.05 and last_step > best_step:
                print("OVERFITTING: final validation is {:.1%} worse than the best. "
                      "{}".format(last_loss / best_loss - 1,
                                  "--load-best shipped the best checkpoint."
                                  if args.load_best else
                                  "This run shipped the LAST checkpoint; re-run with "
                                  "--load-best, or report the selection as unvalidated."))
        else:
            print("\nno validation curve: pass --dev and --eval-steps to get one")


        model.save_pretrained(args.out)
        tok.save_pretrained(args.out)
        (Path(args.out) / "train_config.json").write_text(
            json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

        elapsed = time.time() - t0
        run.log_metric("train_loss", round(float(result.training_loss), 4))
        run.log_metric("steps", int(result.global_step))
        run.note("QLoRA r{} a{} on all linear projections, effective batch {}"
                 .format(args.rank, args.alpha, effective))
        print("\nadapter -> {}".format(args.out))
        print("elapsed {:.2f} GPU-hours -- record this in docs/COMPUTE_BUDGET.md "
              "in the same commit as the run".format(elapsed / 3600))


if __name__ == "__main__":
    main()
