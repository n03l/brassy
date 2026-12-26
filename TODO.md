# TODO

Open work for Brassy. Keep items short. Remove an item when it ships, and say in the commit what was done.

## Music the importer drops
Listed in the import dialog's "Brassy left out…" warning (`skip.*` keys in `src/i18n`):
- [ ] Tuplets other than triplets. They become plain notes, so the bar is too long and its last notes play on top of
      the next bar
- [ ] Grace notes
- [ ] Second voices, chords (only the top note is kept), extra staves, other parts
- [ ] Time signature changes and tempo changes during the song
- [ ] Double dots, notes longer than a whole or shorter than a sixteenth

Dropped **without** a warning (seen in Bella Ciao). Either support them or list them in the warning:
- [ ] Slurs, articulations (tenuto, staccato, accents), breath marks
- [ ] Dynamics (p, f), crescendo and diminuendo
      (playback has one loudness: the trumpet uses VSCO's loud recordings; `scripts/soundfont/build_trumpet.py` could
      add the soft ones as a second velocity layer)
- [ ] Tempo words ("Andante"); the tempo number is kept

## Notation
- [ ] Key signatures: the model has none, so every accidental is written next to its note, and the MusicXML
      export always writes `<fifths>0</fifths>`

## Editor
- [ ] Sixteenth notes: the model and importer support them, but the palette has no button for them
- [ ] Triplets: imported ones are shown, played, kept and exported, but the palette has no button to make or undo them

## Player
- [ ] Phone held sideways: the loop panel needs a scroll inside the side column
- [ ] Phone held upright (< 600px wide) hides the Trumpet, Click and Loop toggles (`.transport .toggles`), so silent
      playback, the metronome and loops can't be reached there (a phone held sideways shows them)
- [ ] Phone held sideways: the editor palette (beside the music) needs a short scroll to reach Delete

## Housekeeping
- [ ] Vite warns that `vite.config.ts` imports `vercel.json` without `with { type: 'json' }`
