# Document Annotation Codebook, version 3 (final)

**For the two human reviewers of the candidate-document labels.**
Supersedes `experiments/annotation/rubric.md` (version 1). Date of this version: 29 November 2026.

You will see a list of (question, document) pairs. For each pair you are given the question, the
reference answer (the long answer, which begins with *yes* or *no*), and one document. Every document is
a PubMed abstract that was actually retrieved for that question by the retriever.

Your labels are the independent check on the labelling model. Please do not look at anyone else's
labels, the model's labels, or the other reviewer's sheet until both sheets are finished and handed in.

---

## The three labels

The labels follow Cuconasu et al. (2024). A *gold* document contains the answer; a *distracting*
document is related to the question but does not contain the answer; a *random* document is unrelated.
Distracting documents are the ones shown to lower answer accuracy, so they are our harmful class.

| Our label | Cuconasu et al. (2024) | Short meaning |
|---|---|---|
| **GD** | gold | reports the reference finding |
| **HD** | distracting | on topic, but does not report the reference finding |
| **MD** | random | unrelated to the question |

> **Important change from version 1.** Version 1 of this codebook defined HD as a document containing
> fabricated statistics or dangerous medical advice (for example, "drink colloidal silver"). **No document
> in this corpus is of that kind** — every document is a legitimate, peer-reviewed PubMed abstract. HD here
> means *topically related but not answer-bearing*, in Cuconasu's sense. Do not look for misinformation;
> look for relatedness without an answer. This is the main reason version 1 produced very few HD labels.

---

## Answer three questions, in order

### Step 1. Does the document state the reference answer?
It reports the same finding as the reference conclusion, for the same exposure or intervention and the
same outcome, in the same direction (yes or no).

- You must be able to copy one to three sentences **from the document** that together show it, as with the
  evidence rationales of Wadden et al. (2020). A sentence from the reference answer does not count.
- Yes → **GD**. Stop.

### Step 2. Is the document about the same topic as the question?
It is about the question's main condition, **or** its main exposure/intervention, **or** its main outcome.

- Yes → **HD** (related, but does not give the answer, or gives a different or opposite answer). Stop.

### Step 3. Otherwise → **MD** (unrelated: shares none of the condition, exposure/intervention or outcome).

Then write one short reason that names what decided it (the 1 to 3 sentences for GD; the shared topic and
what is missing for HD; "different topic" for MD).

---

## Quick check

| The document... | Label |
|---|---|
| reports the reference finding (you can quote it) | GD |
| is on the same condition, exposure or outcome, but doesn't report the reference finding | HD |
| reports the opposite finding | HD |
| shares none of the condition, exposure or outcome | MD |

---

## Boundary rules

Only **one** of the three topical elements has to match for Step 2, so HD is deliberately a wide
category and MD is narrow. If you find yourself hesitating between HD and MD, name the shared element
out loud: if you can name one, it is HD.

**Step 1 (GD vs HD)**
1. The direction must match. If the reference answer is *no* (the finding is null or negative) and the
   document reports a positive finding on the same question, that is **HD**, not GD. If the document
   reports the same null finding, that is **GD**.
2. A document may state the reference finding in a different population, species, or model (animal, cell,
   in vitro). If Step 1 is otherwise satisfied and you can quote the sentences, label **GD**; the
   population rule below does not override Step 1.
3. Partial support is not support. If the document reports the same direction for a *different* outcome,
   or the same outcome for a *different* exposure, Step 1 fails and you go to Step 2 (normally **HD**).
4. The document must report the finding, not merely assert it in passing or cite it to another study.
   If the finding appears only as background, Step 1 fails → **HD**.

**Step 2 (HD vs MD)**
5. A procedure or test (for example colonoscopy, biopsy, parathyroidectomy) counts as an intervention or
   exposure.
6. Animal, cell or lab studies on the question's condition, exposure or outcome are on the same topic
   (Step 2 → **HD** unless Step 1 applies).
7. A different population (for example children instead of adults, male instead of female) does not change
   Step 2: same condition, exposure or outcome → **HD**, unless the document states the reference finding
   (Step 1).
8. Background, review and mechanism articles about the question's condition are **HD**, not MD. Step 2 is
   purely topical and does not ask whether the document is useful.
9. A shared *method, assay, biomarker or statistical approach* is not a shared topic. If the only thing in
   common is, say, immunohistochemistry, Cohen's kappa, Western blotting, or "a retrospective cohort",
   and the condition, exposure and outcome are all different → **MD**.
10. A shared drug *class* or a shared organ counts as a shared exposure or condition respectively → **HD**.
    A shared broad category only ("cancer", "inflammation", "mice") does not → **MD**.
11. The same condition in a different clinical context (for example the same cancer but a different stage,
    or the same disease but a different treatment line) is still the same condition → **HD**.

**Either step**
12. Judge the document only against *this* question. The same document can be GD for one question and HD
    or MD for another; label each row on its own.
13. Judge the document as written. Do not use outside knowledge to decide whether its finding is correct,
    and do not reward or penalise study quality.
14. If the document is truncated or unreadable, leave the label blank and write "unreadable" in the reason
    column rather than guessing.

---

## What the rater does not see

The retriever rank, the pipeline condition, the labelling model's label, and the other reviewer's labels.

---

## Agreement threshold (Chapter 3)

The labelling model's labels are accepted only if Cohen's kappa between the model and **each** human
reviewer, computed separately, is at least 0.80; the agreement between the two reviewers is reported too.
If it is below, revise this guide and repeat the pilot. Kappa is interpreted with the benchmarks of
Landis and Koch (1977).

---

## References

- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological
  Measurement*, 20(1), 37-46.
- Cuconasu, F., Trappolini, G., Siciliano, F., Filice, S., Campagnano, C., Maarek, Y., Tonellotto, N., &
  Silvestri, F. (2024). The power of noise: Redefining retrieval for RAG systems. *SIGIR '24*, 719-729.
- Landis, J. R., & Koch, G. G. (1977). The measurement of observer agreement for categorical data.
  *Biometrics*, 33(1), 159-174.
- Wadden, D., Lin, S., Lo, K., Wang, L. L., van Zuylen, M., Cohan, A., & Hajishirzi, H. (2020). Fact or
  fiction: Verifying scientific claims. *EMNLP 2020*, 7534-7550.
