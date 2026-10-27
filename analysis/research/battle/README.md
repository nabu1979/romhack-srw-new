# Native scheduler bounded audits

These are exact source archives of the private diagnostic scripts. They contain
no ROM, BIOS, save state, decoded RAM, asset or credential bytes. The adjacent
published JSON reports record input/source hashes, explicit model assumptions
and stopping points. They are not real GPU/gameplay acceptance.

To reproduce in the established private workspace, copy both scripts into
`private/research/battle/` and run them there with the previously hash-verified
private original BOOT/MAP, v004 BUILD manifest and captured state RAM in the
paths asserted by the scripts. Do not fetch/commit game data automatically.
`audit_prefence_native_schedule.py` imports the older model at that private path.
It cold-initializes new owned memory and explicitly supplies only the captured
sealed receipt/READY boundary; it does not import stale candidate metadata.

The old model demonstrates a finite-service starvation counterexample at the
post-enqueue VM position. The new model reaches the original StoreImage entry
for fast/slow finite service and compares no-owner native ABI transparency.
It does not execute backup pixels, full raster, complete restoration or a whole
playable game. Separate lifecycle tests use explicit DMA/CLUT models for those
later state-machine paths. No queue cancellation/forced completion is used by
these scheduler audits.
