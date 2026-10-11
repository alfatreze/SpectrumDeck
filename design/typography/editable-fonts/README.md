# SpectrumDeck editable fonts

Install the OTF and six TTF files in this folder using Font Book, then restart Figma Desktop (or its local font service for browser Figma). The Tamzen conversions use separate family names for 5×9, 6×12, 7×14 and 10×20 strikes; select the matching family and size. Do not install only one generic Tamzen face and resize it.

Departure Mono Regular: SpectrumDeck wordmark 22 px / 28 px line.
Tamzen 10×20 Bold: headings 20 px / 24 px line.
Tamzen 7×14 Bold: game titles 14 px / 18 px line.
Tamzen 6×12 Regular/Bold: body 12 px / 16 px line; hints 12 px / 14 px line.
Tamzen 5×9 Regular: nonessential micro text 9 px / 12 px line.
Tamzen 7×14 Regular: larger-text body 14 px / 18 px line.

In the SpectrumDeck Figma file, import `design/figma/font-update-plugin/manifest.json` through Plugins → Development → Import plugin from manifest, then run **SpectrumDeck Typography Update**. It preflights every required font before changing shared styles, preserves style IDs, and assigns a separate wordmark style to the Library header master. Run only in the existing SpectrumDeck file; its style/node IDs are file-specific. Inspect screen layout after application.

The connector currently cannot see these fonts; no Figma font switch is claimed. The update script is also available at `design/figma/apply-selected-typography.js`.

Generated Tamzen outlines trace the source bitmap cells exactly and supplement four arrow icons. Retain Tamzen-LICENSE.txt when distributing. Departure Mono is the original OTF; retain DepartureMono-OFL.txt. Sources and hashes are recorded in `assets/fonts/spectrumdeck-v1/manifest.json`.
