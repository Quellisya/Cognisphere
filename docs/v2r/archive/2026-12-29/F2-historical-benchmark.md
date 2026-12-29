# F2 early isolated HTTP benchmark (historical)

Candidate: `99020db11a89d55500798b90410ca965273ffd7b` on `f2-dec27`; baseline `739d0f84b17c7bfd137b350905c9b734ba7ec837`. Historical measurements from December 27, 2026, using generated synthetic fixtures and actual loopback HTTP, not user data or a current release sign-off.

| Workload | First index | Homepage P50/P95 | Page 500 P50/P95 |
| --- | ---: | ---: | ---: |
| 100,000 Markdown items | 122.111 s | 35.42/53.63 ms | 30.39/39.88 ms |
| 10,000 knowledge items + recipes | 16.513 s | 43.27/56.42 ms | 42.13/57.81 ms |

Each completed workload reconciled 10,000 distinct same-name IDs. Earlier serial loading timed out at 600 seconds. The results are endpoint-specific; they are not the later raw full-text, managed 100k, or complex review acceptance. No current performance target or formal G5 is implied.

The benchmark data were deterministic generated Markdown (`qa/f2_http_perf.py` and `qa/d2_fixture.py` in the original candidate). Obsolete generated raw fixture folders may be reconstructed; raw response logs, database records, source reports, and the candidate Git objects are retained separately. Removing original fixture files reduces the ability to recheck their original byte-level state, and a new run is not historical timing evidence.
