Reference (corrected): 708/720. Threshold 705/720 and one-sided McNemar p >= 0.05.

| Arm | ok/720 | vs 705 | paired | only ref ok (b) | only cand ok (c) | p | token mismatches |
|---|---|---|---|---|---|---|---|
| A | 700 | not met | 720 | 15 | 7 | 0.0669 | 0 |
| B | 703 | not met | 720 | 13 | 8 | 0.1917 | 0 |
| C | 695 | not met | 720 | 19 | 6 | 0.0073 | 0 |

### A: 20 failed slots

- by context: {"131072": 8, "262144": 2, "32768": 10}
- miss kind: {"decoy": 18, "other": 2}
- reference also failed the slot: {"false": 15, "true": 5}
- needle in the prompt's third: {"first": 10, "last": 6, "middle": 4}
- dense versus KV split (CR06 factorial cells, 32K only): {"all cells": 1, "dense": 1, "mixed": 8, "no factorial cell at this context": 10}

| ctx | seed | project | tokens | needle pos | ~token offset | kind | ref also failed | split |
|---|---|---|---|---|---|---|---|---|
| 131072 | 8 | glacier | 124071 | 0.1954 | 24243 | other | False | no factorial cell at this context |
| 131072 | 16 | spruce | 124164 | 0.5037 | 62541 | decoy | False | no factorial cell at this context |
| 131072 | 2012 | juniper | 123443 | 0.8795 | 108568 | decoy | False | no factorial cell at this context |
| 131072 | 2013 | spruce | 123346 | 0.1349 | 16639 | decoy | True | no factorial cell at this context |
| 131072 | 2016 | lagoon | 123338 | 0.0767 | 9460 | decoy | False | no factorial cell at this context |
| 131072 | 2025 | topaz | 123406 | 0.4358 | 53780 | decoy | False | no factorial cell at this context |
| 131072 | 2041 | pumice | 123452 | 0.7539 | 93070 | decoy | False | no factorial cell at this context |
| 131072 | 2041 | xenon | 123452 | 0.1117 | 13790 | decoy | False | no factorial cell at this context |
| 262144 | 2004 | marble | 249926 | 0.2834 | 70829 | decoy | True | no factorial cell at this context |
| 262144 | 2018 | topaz | 249818 | 0.9595 | 239700 | other | False | no factorial cell at this context |
| 32768 | 11 | obsidian | 25783 | 0.2373 | 6118 | decoy | False | mixed |
| 32768 | 17 | zephyr | 25657 | 0.6035 | 15484 | decoy | False | mixed |
| 32768 | 28 | topaz | 25735 | 0.0478 | 1230 | decoy | False | mixed |
| 32768 | 2009 | sable | 25319 | 0.7057 | 17868 | decoy | False | mixed |
| 32768 | 2013 | delta | 25407 | 0.127 | 3227 | decoy | True | mixed |
| 32768 | 2016 | indigo | 25340 | 0.7418 | 18797 | decoy | False | mixed |
| 32768 | 2032 | tundra | 25404 | 0.4017 | 10205 | decoy | False | mixed |
| 32768 | 2061 | onyx | 25407 | 0.9517 | 24180 | decoy | True | mixed |
| 32768 | 2067 | xenon | 25376 | 0.0428 | 1086 | decoy | True | all cells |
| 32768 | 2079 | quartz | 25450 | 0.0694 | 1766 | decoy | False | dense |

### B: 17 failed slots

- by context: {"131072": 9, "262144": 2, "32768": 6}
- miss kind: {"decoy": 10, "missing": 1, "other": 6}
- reference also failed the slot: {"false": 13, "true": 4}
- needle in the prompt's third: {"first": 8, "last": 2, "middle": 7}
- dense versus KV split (CR06 factorial cells, 32K only): {"all cells": 1, "mixed": 4, "no factorial cell at this context": 11, "none": 1}

| ctx | seed | project | tokens | needle pos | ~token offset | kind | ref also failed | split |
|---|---|---|---|---|---|---|---|---|
| 131072 | 12 | marble | 123822 | 0.0742 | 9188 | other | False | no factorial cell at this context |
| 131072 | 25 | garnet | 124107 | 0.0489 | 6069 | other | False | no factorial cell at this context |
| 131072 | 2001 | lagoon | 123317 | 0.3799 | 46848 | decoy | False | no factorial cell at this context |
| 131072 | 2013 | spruce | 123346 | 0.1349 | 16639 | missing | True | no factorial cell at this context |
| 131072 | 2023 | velvet | 123306 | 0.17 | 20962 | other | False | no factorial cell at this context |
| 131072 | 2024 | willow | 123395 | 0.6336 | 78183 | decoy | False | no factorial cell at this context |
| 131072 | 2029 | onyx | 123352 | 0.1367 | 16862 | decoy | False | no factorial cell at this context |
| 131072 | 2043 | lagoon | 123442 | 0.7381 | 91113 | decoy | False | no factorial cell at this context |
| 131072 | 2052 | glacier | 123356 | 0.241 | 29729 | other | False | no factorial cell at this context |
| 262144 | 2003 | garnet | 249784 | 0.6474 | 161710 | decoy | False | no factorial cell at this context |
| 262144 | 2015 | sable | 249891 | 0.6092 | 152234 | decoy | False | no factorial cell at this context |
| 32768 | 2009 | sable | 25319 | 0.7057 | 17868 | other | False | mixed |
| 32768 | 2013 | delta | 25407 | 0.127 | 3227 | other | True | mixed |
| 32768 | 2032 | tundra | 25404 | 0.4017 | 10205 | decoy | False | mixed |
| 32768 | 2054 | harbor | 25397 | 0.5819 | 14779 | decoy | False | mixed |
| 32768 | 2063 | obsidian | 25394 | 0.5333 | 13543 | decoy | True | none |
| 32768 | 2067 | xenon | 25376 | 0.0428 | 1086 | decoy | True | all cells |

### C: 25 failed slots

- by context: {"131072": 9, "262144": 9, "32768": 7}
- miss kind: {"decoy": 17, "missing": 2, "other": 6}
- reference also failed the slot: {"false": 19, "true": 6}
- needle in the prompt's third: {"first": 13, "last": 3, "middle": 9}
- dense versus KV split (CR06 factorial cells, 32K only): {"all cells": 1, "dense": 1, "mixed": 5, "no factorial cell at this context": 18}

| ctx | seed | project | tokens | needle pos | ~token offset | kind | ref also failed | split |
|---|---|---|---|---|---|---|---|---|
| 131072 | 3 | falcon | 123552 | 0.2086 | 25773 | decoy | False | no factorial cell at this context |
| 131072 | 12 | marble | 123822 | 0.0742 | 9188 | decoy | False | no factorial cell at this context |
| 131072 | 13 | quartz | 123576 | 0.1688 | 20860 | decoy | False | no factorial cell at this context |
| 131072 | 16 | spruce | 124164 | 0.5037 | 62541 | decoy | False | no factorial cell at this context |
| 131072 | 18 | indigo | 123112 | 0.549 | 67588 | decoy | False | no factorial cell at this context |
| 131072 | 2013 | spruce | 123346 | 0.1349 | 16639 | decoy | True | no factorial cell at this context |
| 131072 | 2014 | delta | 123406 | 0.1618 | 19967 | other | False | no factorial cell at this context |
| 131072 | 2022 | spruce | 123393 | 0.2293 | 28294 | decoy | False | no factorial cell at this context |
| 131072 | 2051 | zephyr | 123314 | 0.6144 | 75764 | decoy | False | no factorial cell at this context |
| 262144 | 2004 | marble | 249926 | 0.2834 | 70829 | decoy | True | no factorial cell at this context |
| 262144 | 2008 | delta | 249809 | 0.3848 | 96127 | missing | False | no factorial cell at this context |
| 262144 | 2008 | iris | 249809 | 0.5618 | 140343 | missing | False | no factorial cell at this context |
| 262144 | 2012 | pumice | 250006 | 0.6246 | 156154 | decoy | True | no factorial cell at this context |
| 262144 | 2015 | sable | 249891 | 0.6092 | 152234 | other | False | no factorial cell at this context |
| 262144 | 2018 | topaz | 249818 | 0.9595 | 239700 | decoy | False | no factorial cell at this context |
| 262144 | 2019 | raven | 249781 | 0.1744 | 43562 | other | False | no factorial cell at this context |
| 262144 | 2022 | sable | 249820 | 0.3423 | 85513 | other | False | no factorial cell at this context |
| 262144 | 2024 | raven | 249767 | 0.9514 | 237628 | other | False | no factorial cell at this context |
| 32768 | 0 | cypress | 25517 | 0.2336 | 5961 | decoy | False | mixed |
| 32768 | 24 | tundra | 25488 | 0.0643 | 1639 | decoy | False | mixed |
| 32768 | 2013 | delta | 25407 | 0.127 | 3227 | decoy | True | mixed |
| 32768 | 2020 | juniper | 25365 | 0.6424 | 16294 | decoy | False | mixed |
| 32768 | 2061 | onyx | 25407 | 0.9517 | 24180 | decoy | True | mixed |
| 32768 | 2067 | xenon | 25376 | 0.0428 | 1086 | decoy | True | all cells |
| 32768 | 2079 | quartz | 25450 | 0.0694 | 1766 | other | False | dense |
