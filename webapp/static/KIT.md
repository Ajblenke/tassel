# Forest kit for the Tassel write-up

Place decorative SVGs at board edges or in their own space.
Keep the middle of boards clear for reading.
Add `aria-hidden="true" focusable="false"` to decorative SVGs and match the symbol's viewBox.
Griffins should appear at only three or four spots across the page, counting the hero.

```html
<svg class="touch-vine-tl" viewBox="0 0 169 129" aria-hidden="true" focusable="false">
  <use href="static/writeup-doodles.svg#vine-corner"></use>
</svg>
```

| Symbol | viewBox | CSS class and placement |
| --- | --- | --- |
| `vine-corner` | `0 0 169 129` | `.touch-vine-tl`, `.touch-vine-tr`, `.touch-vine-bl`, `.touch-vine-br` pin it to the named corner of a positioned wrapper with clearance above or below. |
| `leaf-sprig` | `0 0 72 60` | `.touch-leaf` sits in the flow of a reserved space. |
| `firefly-cluster` | `0 0 92 58` | `.touch-fireflies` sits in the flow and stays still. |
| `toadstool-pair` | `0 0 88 60` | `.touch-toadstools` sits in the flow near a lower edge. |
| `pressed-leaf` | `0 0 94 66` | `.touch-pressed-leaf` pins the cluster inside the upper right of a positioned page with a clear corner. |
| `griffin-crooked-cap` | `-8 0 206 170` | `.touch-griffin` centers the waiting griffin with its cap askew. |
| `griffin-tangled` | `-8 0 206 170` | `.touch-griffin` centers the griffin tangled in red string. |
| `griffin-goggles` | `-8 0 206 170` | `.touch-griffin` centers the griffin with oversized safety goggles. |
| `griffin-sleeping` | `0 0 190 115` | `.touch-griffin` centers the curled-up sleeping griffin. |
| `star` | `0 0 64 64` | Existing Tassel logo with explicit dimensions. |
| `lamp` | `0 0 174 196` | Existing `.desk-lamp` in writeup.css. |
| `footsteps` | `88 4 48 34` | Existing `.footsteps` in writeup.css. |
| `griffin` | `-8 0 206 170` | Existing `.hero-griffin` in writeup.css. |
| `griffin-paws` | `-8 0 206 170` | Existing `.card-paws` in writeup.css overlays the install card. |

The opening also uses `.dawn-clearing` for the illustrated backdrop and `.leaf-notebook` for the beliefs page.

| Class on `section.chapter` | Color property | Stops |
| --- | --- | --- |
| `.sky-dawn` | `--sky-dawn` | `start` and `why` |
| `.sky-day` | `--sky-day` | `built`, `how`, `defenses`, and `tests` |
| `.sky-evening` | `--sky-evening` | `future` |
| `.sky-night` | `--sky-night` | `demo` |
