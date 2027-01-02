from common21 import tok
import json
tasks="""Write a Python generator for reading a large file in fixed chunks.\n\ndef read_chunks(path, size=65536):
|Explain why sorting timestamps as strings may fail for mixed time zones. Give an example.\n\nThe problem is
|Write a SQL query to return the latest successful run per job from runs(id,job,status,started_at).\n\nSELECT
|List three likely causes of a timeout that occurs only during the morning traffic spike.\n\n1.
|Create a Rust function for counting distinct characters in a string.\n\nuse std::collections::HashSet;\n\npub fn count_unique(
|Translate the following into French. The cloud over the lake had turned pink and the ducks were asleep.\n\nFrench translation:
|Format the record as JSON with keys first, last and city. Record: Casey Lambert, Portland.\n\n{
|A small telescope collected 343 samples over 7 hours. Calculate the average number of samples per hour. Show the calculation.\n\nWe need to
|Write a TypeScript interface for a retry policy with optional randomized backoff.\n\nexport interface RetryPolicy {
|Explain why a disk cache needs an eviction policy even when access is mostly sequential.\n\nA disk cache
|Write a short opening paragraph of a mystery set in an old Seattle ferry terminal.\n\nAt midnight
|Create a shell script that counts lines in all text files beneath the current directory, handling spaces in names.\n\n#!/usr/bin/env bash\n"""
print(json.dumps([tok.encode(x.replace('\\n','\n'),parse_special=False) for x in tasks.split('|')]))
