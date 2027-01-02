# Guarded local project source identity

Normal project and preview exports now check the validated project manifest,
each referenced shot and its captured dependency identities both before
rendering and immediately before publishing the verified MP4. An edit to an
already decoded image can otherwise escape the lazy scene-load checks; it
must not produce a silently stale output. A range preview conservatively
guards the entire validated project, not only the selected range.

The existing shared local file stamps now include nanosecond change time
(`st_ctime_ns`) alongside device, inode, byte count and nanosecond modification
time. Path-based checks, open-descriptor checks, audio mixer and checkpoint
fingerprints agree on this in-memory tuple. No persisted format or digest
algorithm changes. A same-length write with explicitly restored modification
time is detected on the tested Linux filesystem. The PCM mixer also discards
its partial private output if it observes a changed source while mixing.
Existing content-digest and frame-receipt verification remains in place.

These are bounded metadata checks at operation boundaries, not a supported
workflow for editing a source while export is running. They are not a
filesystem transaction, cryptographic source authentication, or a guarantee
against an undetectable race after the final check. Changes in file metadata
alone can conservatively require reopening the project. Direct standalone
scene exports and arbitrary custom render wrappers do not acquire the
ordinary project-boundary guard; frame-job/batch exports retain their own
source closure/receipt verification and compatible descriptor guards.

## Reproduce

```sh
python -m unittest discover -s tests -p 'test_render_source_identity.py' -v
```

The new regressions exercise same-size/restored-mtime master and mix source
edits, a source edit during actual block mixing, a checkpoint fingerprint
after an edit, and edits between successful native encoder verification and
publication for project and range preview. No candidate output should remain
when the guard rejects the change. These checks add metadata operations but
no image or audio payload copies; no universal speed or memory benefit is
claimed. Ordinary unchanged inputs must retain the native media bytes.
