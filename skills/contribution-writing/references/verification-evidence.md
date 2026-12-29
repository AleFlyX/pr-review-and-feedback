# Show the behavior that changed

Keep local paths, private links and sensitive details out of public text. For a reuse question alone, assess the evidence and stop.

## Establish what was verified

- Inspect attachments, CI artifacts and check outputs, including ignored directories. Preserve originals. Verify link access for the audience.
- Check each image against the relevant revision and claim. Reuse valid captures. Compare the same view, data and viewport. If feasible and authorized, capture missing states and inspect the results.
- Screenshots show visible states. Verify actions, persistence and nonvisual behavior with appropriate interaction or functional checks.

## Deliver UI evidence

Check the target branch's instructions and template. For text-only requests give just text and flag unmet requirements. Keep replacements at their original destination. Use [description sync](description-sync.md) for body edits.

| What you verified | What to deliver |
| --- | --- |
| Project UI rule | Follow its format, location and audience. “Attach screenshots” alone needs no extra comment or report. Never mirror restricted evidence publicly. |
| Confirmed no UI rule | For a new PR or MR draft with visible changes, include matched before/after screenshots once in the body or a paste-ready comment. |
| Rules or comments inaccessible | Explain the limitation and hand off available evidence privately. |

For local images, label placeholders in the draft and privately map each to a usable file (e.g. Before → `captures/original.png`, After → `captures/updated.png`). If an image is missing, say which one, why, how to check manually and what remains to do.

If a report is required, draft-only permission means naming its path and pending steps without writing it. With permission to create that report and matching captures, generate it there and verify the images load. Check upload and posting permissions separately. Verify published media before claiming success or retrying.

## Other evidence

| Claim | Relevant check |
| --- | --- |
| Bug fix | Original failure at the baseline, same case after, nearby unaffected case |
| API or migration | Matched requests and errors, old client or stored data, upgrade and recovery |
| Performance | Same environment, inputs and workload, comparable measurements with spread |
| Concurrency | Controlled interleaving, individual results and final stored state |
| Model-driven UI | Distinguish simulated output, real model response, persistence and restored interaction |

Identify checks actually run, skipped or still proposed. Include the result and the revision tested. Do not paste raw logs just to fill a template.
