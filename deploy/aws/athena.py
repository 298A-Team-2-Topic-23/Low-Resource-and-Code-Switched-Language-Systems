#!/usr/bin/env python3
"""
Write the Athena statements for the ETL warehouse, one file per statement.

    python3 deploy/aws/athena.py SCHEMA_DIR BUCKET DATABASE OUT_DIR

SCHEMA_DIR holds the table schemas the job saves to s3://BUCKET/warehouse/_schemas/
(one JSON list of {name, type} per table). For each table this writes a DROP and a
CREATE EXTERNAL TABLE over s3://BUCKET/warehouse/<table>/ -- dropping an external
table removes only its definition, never the data -- and then the views in
deploy/aws/views.sql. deploy/aws/deploy.sh runs the files in name order, because
Athena takes one statement per query.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# BigQuery-style types the job records -> Athena (Hive DDL) types. Timestamps are
# stored as ISO-8601 strings; the views convert them with from_iso8601_timestamp.
TYPES = {"INT64": "bigint", "FLOAT64": "double", "STRING": "string", "BOOL": "boolean",
         "TIMESTAMP": "string"}


def table_ddl(table, schema, bucket, database):
    cols = ",\n  ".join("`{}` {}".format(c["name"], TYPES.get(c["type"], "string")) for c in schema)
    return [
        "DROP TABLE IF EXISTS `{}`.`{}`".format(database, table),
        "CREATE EXTERNAL TABLE `{db}`.`{t}` (\n  {cols}\n)\n"
        "ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'\n"
        "LOCATION 's3://{b}/warehouse/{t}/'".format(db=database, t=table, cols=cols, b=bucket),
    ]


def view_statements(database):
    sql = (HERE / "views.sql").read_text(encoding="utf-8").replace("DATABASE", database)
    body = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    return [s.strip() for s in body.split(";") if s.strip()]


def statements(schema_dir, bucket, database):
    out = ["CREATE DATABASE IF NOT EXISTS `{}`".format(database)]
    for path in sorted(Path(schema_dir).glob("*.json")):
        out += table_ddl(path.stem, json.loads(path.read_text()), bucket, database)
    return out + view_statements(database)


def main(argv):
    schema_dir, bucket, database, out_dir = argv
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.sql"):
        old.unlink()
    stmts = statements(schema_dir, bucket, database)
    for i, s in enumerate(stmts, 1):
        (out / "{:03d}.sql".format(i)).write_text(s + "\n", encoding="utf-8")
    print("{} Athena statements -> {}".format(len(stmts), out))


if __name__ == "__main__":
    main(sys.argv[1:])
