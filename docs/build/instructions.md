---
title: Picture instructions
description: Printable, step-by-step drawings for building the Perch feeder house and fitting its electronics, as a web page or a PDF.
card: /screenshots/instructions-cover.webp
---

# Picture instructions

Step-by-step drawings for building the feeder house and fitting the electronics inside it, made to be printed and taken to the workshop.

[![The cover of the picture instructions: a drawing of the feeder house with a solar panel on each roof slope](/screenshots/instructions-cover.webp)](/assembly/)

<div class="actions">

[Open the instructions](/assembly/){.brand}
[Download the PDF (4 MB)](/assembly/perch-assembly.pdf){download="perch-assembly.pdf"}

</div>

## What's inside

1. **Read this first**: test the electronics on the bench before building, and the battery safety rules, including the order to connect things in.
2. **Tools** for the whole build. The store can make the straight cuts if you bring the cut list.
3. **Parts**: cut parts are lettered and hardware is numbered, the same labels as in the [shopping list](/build/shopping). Lay everything out and count it first.
4. **Cut the parts**: where each part comes from on each board, dowel, pipe and rod.
5. **Drill the parts**: every hole, with its size and place, while the parts lie flat.
6. **Build the house**: glued and screwed, step by step, from the floor and walls up.
7. **Fit the electronics**: the Pi box, the camera, the battery and charger, and the service box, with the fuses going in last.
8. **Hang it, fill it and charge it**: the pole, the baffle, the first seed and the first power-up.

The electronics' bench tests and wiring, and setting Perch up once it's hanging, are in [Wiring and bench tests](/build/assembly).

## Printing

The PDF is ready to print, one sheet to a page. To print from the web page instead, use your browser's **Print**: the menu is left out and each sheet starts on a new page.

## Changing them

The instructions are one web page, `docs/assembly/index.html`, which draws its pictures with its own script. The PDF is printed from it with `scripts/build-docs-pdf.sh`. Change the page, and the repository's git hook rebuilds the PDF in the same commit: see [Editing the picture instructions](https://github.com/pat-eason/perch#editing-the-picture-instructions).
