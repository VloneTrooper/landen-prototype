# Five-minute live demo script (final presentation)

**Setup before class:** `python -m landen demo`, then `python -m landen serve`. Open http://localhost:8000, choose cycle **2026-Q3**, and type a reviewer name.

1. **The problem (30 s).** Open the **All fields** tab. "Thirty startups, six federal metrics each. Founders wrote free text. Green values were filled automatically at high confidence. Amber ones need a person."
2. **The headline trap (60 s).** In **Review queue**, open *GrainTech · Jobs created*. Point to the source sentence: "brought Maria on full-time in March, plus two part-time contractors." Landen proposes **0**: March is outside Q3, and contractors aren't jobs. Note the flag and the excluded-contractor note. Click **Accept**.
3. **Money that isn't private capital (45 s).** Open *GrainTech · Private capital raised*: a soft-circled $500k round was excluded. Then open *Mesa Labs* in **All fields**: the $40k of EDA money was excluded and the $60k bridge note was counted.
4. **Asking instead of guessing (45 s).** Open *Wasatch Wattage · Jobs created* ("brought on a new installer in august"). Click **Ask founder** and show the drafted question. "The system never guesses employment type."
5. **Demographics guardrail (20 s).** Mesa Labs' demographics are blank, so the field says "Not reported." It is never inferred, and demographics never go to the LLM.
6. **Accountability (40 s).** Open **Report & sign-off**. Export is blocked while items are open. Show the **Audit log**: every accept, edit, and question, with who did it and when.
7. **Honest results (40 s).** Run `python -m landen eval --set stress` in a terminal, or show `docs/EVALUATION.md`. Offline rules hit 100% on our own templates but only 86% on blind messy text, with 8 wrong values that would have skipped review. "That's exactly why the design pairs an LLM with mandatory human review, and why we test on data the rules have never seen."
