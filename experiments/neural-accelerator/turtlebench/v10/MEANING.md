# What the turtle understood on Spatial

V10's main gain was **reading more prompts**. It produced an inspectable program for 96 of the 128 distinct instructions. V9 did so for 67. Of the 29 newly covered instructions, V10 interpreted 23 correctly from condition through job choice.

On the 67 instructions both systems compiled, they understood the same 53 conditions correctly. V10 reversed the true and false jobs on eight of those 53. This left 45 fully correct shared programs for V10 and 53 for V9.

| Minecraft Spatial, after freezing | V9 | V10 |
| --- | ---: | ---: |
| Instructions with an inspectable program | 67 | 96 |
| Correct condition, including material and region | 53 | 80 |
| Correct assignment of both jobs to answers | 67 | 84 |
| Individual passes that hid an incorrect program | 14 of 120 | 16 of 152 |
| Two-world passes that hid an incorrect program | 0 of 53 | 0 of 68 |
| Additional two-world passes on uninspectable fallback | 11 | 4 |
| All four episodes passed per assignment | 26 of 64 | 33 of 64 |
| All four passed with equivalent programs on both orders | 25 | 33 |

## Two distinct failure modes

**Where the answer cue appears.** V10 mapped the jobs correctly on **80 of 80** compiled prompts where the cue came first, compared with **4 of 16** where it followed the action, as in “Move one block right if true.” V9 got 55 of 55 and 12 of 12 respectively. These are different sets of compiled prompts. The comparison describes this wording pattern and cannot establish the cause on its own.

**Which region gets counted.** All 16 V10 condition errors dropped the left or right restriction on the second side of the comparison. The materials, stock references, arithmetic signs and comparator were otherwise correct. In `spatial-10-a-1` both systems compared one diamond block on the left with three in the whole display. The question asked whether the left and right counts were equal. They were both one. In `spatial-10-b-1` the counts became two and one. Comparing two with three gave the correct answer by accident.

## Reading the evidence

The [audit](meaning.py) pairs two fresh Minecraft sessions per exact prompt. It reconstructs counts from the raw opening scan, then checks the logged operands, comparison, branch, action mapping and verifier outcome. For V10, 90 programs came from the spatial reader and six came through the inherited V9 reader. The 32 remaining prompts used V8 fallback with no symbolic program. Fallback contributes to game scores but is excluded from semantic accuracy.

The [sealed formulas](sealed/sites.py) and [independent verifier](sealed/verifier.py) supply the expected conditions. Slots one and two always contain bricks and glass respectively. The audit expands each region to material indicators on the 15 display positions. It recognizes reordered sums, linear rearrangement, integer threshold shifts and reversed comparisons. A complemented condition with swapped jobs is also an equivalent decision. No extra matches arose from these allowances. Each logical assignment requires two worlds and both action orders. The 32 layout pairs are the independent comparison units.

The [per-instruction records](meaning.json) include the source episode IDs, both sets of counts, primitive commands, logged clause structure and success flags. Run this from the neural-accelerator directory to check them against the archive.

```sh
deps/harbor/bin/python -B -m turtlebench.v10.meaning --check
```
