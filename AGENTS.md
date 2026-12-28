# Animei coding and production instructions

- Keep the engine agent-first, local and light. Select the smallest real feature that serves the production goal.
- Keep artwork, rig, cue and render phases separate. Do not auto-install desktop applications, execute fetched scripts, upload private files, or use paid tools automatically.
- Write scenes that pass validate; preview the opening, primary action and payoff. Review continuous motion and final decode; correct awkward acting, clipping and incoherent depth instead of sending a mock-up.
- Preserve any explicitly supplied canonical character's artwork; never change character identity or invent protected character copies. Use only authorized recordings and source assets.
- Never commit private character art, recordings, credentials, caches or renders. The neutral example is public-safe. Do not treat synthetic mouth cue data as real recognition.
- Use the actual user-recorded speech or rights-cleared voice and generate real Rhubarb cues separately; do not generate or fetch protected soundtracks.
- Tests: python -m unittest discover -s tests -v. Verify real CLI MP4 export and decoded frames when touching renderer. State what was tested versus planned.
