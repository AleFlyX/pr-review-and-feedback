# Show the behavior that changed

Match the evidence to the claim and the reviewed revision. Keep local paths, private links and sensitive details out of public text.

## Establish what was verified

- Inspect available attachments, CI artifacts and outputs named by the project's checks. Look inside relevant output directories directly, even if ignored by version control. A failed rerun can coexist with useful earlier evidence.
- Check the revision, inputs and state shown. An old image can illustrate a baseline. It cannot establish the current result. For fresh captures, use comparable conditions. Inspect the image when possible.
- Distinguish what an image shows from what an interaction test proves. For nonvisual behavior use a functional check. If blocked, explain the gap and give a repeatable manual check.

## Deliver UI evidence

Follow any project UI rule, even just “attach screenshots”. Unspecified placement does not call for an extra comment. If you cannot check the rules, flag the gap. Keep replacements at their original destination. Use [description sync](description-sync.md) for body edits.

For a **visible PR or MR draft** with no applicable UI rules, proactively include one separate screenshot comment draft unless the user wants text only. If comments are unavailable, give the user the evidence privately.

Example for a PR with no UI rules and existing local captures

> **Comment draft**
> At narrow widths the dialog now fits on screen. Both actions are visible.
> Before — attach the original image here. After — attach the updated image here.

**Private handoff outside the draft**
Attach `captures/original.png` and `captures/updated.png` respectively. The supplied test log confirms keyboard navigation. I did not rerun it.

Use actual files or explain what is missing. A shared link is fine when it works for the intended reader. Upload or post only within authorization. Verify published images and check for prior success before retrying.

## Other evidence

| Claim | Relevant check |
| --- | --- |
| Bug fix | Original failure at the baseline, same case after, nearby unaffected case |
| API or migration | Matched requests and errors, old client or stored data, upgrade and recovery |
| Performance | Same environment, inputs and workload, comparable measurements with spread |
| Concurrency | Controlled interleaving, individual results and final stored state |
| Model-driven UI | Distinguish simulated output, real model response, persistence and restored interaction |

Identify checks actually run, skipped or still proposed. Include the result and the revision tested. Do not paste raw logs just to fill a template.
