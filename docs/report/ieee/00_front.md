@**GitHub:** github.com/298A-Team-2-Topic-23/Low-Resource-and-Code-Switched-Language-Systems  ·  **Linear:** linear.app/298a-team-2-topic-23
@*Final Report · 12/07/2026*

!ABSTRACT
Hinglish — conversational Hindi–English code-mixing written in the Roman
alphabet — is spoken by hundreds of millions of people and has no standard
orthography, so the same word appears as *nahi*, *nhi* or *nahin*. This report
presents an adaptation and evaluation framework for Hinglish generation built
on a 7B open-weight backbone. We derive source-disjoint splits from the HinGE
corpus (3,738/468/468) that regenerate byte-identically, adapt the backbone
with QLoRA (80.7M trainable parameters, 1.06%) across three seeds on an A100,
and evaluate with a character n-gram metric chosen before any result existed.
The central finding is methodological and negative. Our pre-registered primary
metric, raw chrF++, ranked the untouched English source at 62.15 — above every
system we built and above a human translator at 33.90. The metric was measuring
English retention, not translation. We detected this through a tokenizer study,
re-registered a masked variant (chrF++_hi) with a validity rule committed before
rescoring, and show an ablation arm that wins on all five surface metrics while
losing 13.293 chrF++_hi by copying more English. We report a documented failure
to reproduce our published baseline, a prototype that serves locally rather than
in the cloud, and an evaluation set that stands at 0 of 800 items. Every result
is regenerable from a frozen manifest; 413 tests pass from a clean clone.

!INDEX
Code-switching, Hinglish, low-resource NLP, parameter-efficient fine-tuning,
QLoRA, machine translation evaluation, chrF++, metric validity, reproducibility.
