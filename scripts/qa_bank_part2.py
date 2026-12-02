"""Categories 6–10 (Q51–Q100) of SafeMedAI's 100 Research Defense Questions & Answers."""

PART2_CATEGORIES = [
    (
        "Category 6: Experimental Setup and Procedures (Q51–Q60)",
        [
            (
                51, "Core",
                "Walk us through the exact 12-step experimental execution sequence recorded in Appendix A.",
                "We pooled 211,269 PubMedQA abstracts and split queries 1,000/250/500 (seed 42); retrieved 50 candidates per query (25,000 test pairs) with leave-self-out; finalized Annotation Codebook v3 (14 boundary rules) and relabelled train/val/test/gpt300; trained 3 BiomedBERT seeds strictly on train and froze winning Seed 42 (τ=0.32) strictly on validation; scored the 25,000 test candidates once through Stages 2 and 3; regenerated all 1,000 binary-only Stage 4 answers (`seed=42`); blinded and shuffled all 1,000 answers for `gpt-4o` Stage 5 judging; completed 300-pair human label validation and judge/generator reliability audits; and executed all pre-specified statistical tests.",
                None
            ),
            (
                52, "Technical",
                "How did you ensure Control and Treatment received identical Stage 1 candidates?",
                "`rescore_current_filter.py` loaded the exact frozen 25,000 test `(query, candidate)` pairs recorded during Stage 1 FAISS retrieval, applied Codebook v3 labels identically to both Control and Treatment via `resolve_control_top5_labels()`, and `run_benchmark.py --from-rescore` passed those exact Stage 3 Top-5 contexts directly to Stage 4—guaranteeing 100% Stage 1 parity without re-indexing FAISS.",
                None
            ),
            (
                53, "Core",
                "Why did you train across three random seeds (42, 43, 44) instead of just one training run?",
                "Fine-tuning transformer classifiers can exhibit seed variance across random initializations and batch orderings. Training `BiomedBERT-base` across three independent seeds (42, 43, 44) proved rock-solid performance stability—validation F1 = 0.7557 (SD 0.0025) and AUROC = 0.8788 (SD 0.0024)—while honestly documenting that the F1-maximizing τ ranged from 0.15 to 0.32 across a flat optimum.",
                None
            ),
            (
                54, "Technical",
                "Seed 42 and Seed 43 ran on Colab Tesla T4 while Seed 44 ran on a local RTX 4060 Laptop GPU. Could different GPUs invalidate the 3-seed comparison?",
                "No. All three seeds used identical code, identical `train_v3.jsonl` and `val_v3.jsonl` splits, identical hyperparameters (`lr=2e-5`, 3 epochs, 512 tokens, `class_weighting=sqrt`, effective batch size 32 via gradient accumulation), and `bf16` mixed precision. In fact, Seed 44 on the RTX 4060 achieved validation F1 = 0.7565 and AUROC = 0.8795—within 0.0013 of Seed 42 on the Colab T4 (F1 = 0.7576, AUROC = 0.8808)—demonstrating cross-hardware reproducibility.",
                None
            ),
            (
                55, "Core",
                "Why did you use two separate OpenAI models—`gpt-4o-mini` for generation and `gpt-4o` for judging—and never mix judges within a run?",
                "Using the same LLM as both generator and judge introduces self-preference bias (Zheng et al., 2023), where a model favors its own phrasing and overlooks its own unsupported claims. `run_benchmark.py` explicitly enforces `judge.model != generator.model` and aborts otherwise. Within each complete N = 500 run, every single one of the 1,000 answers was judged strictly by `gpt-4o`.",
                None
            ),
            (
                56, "Technical",
                "How did you validate that Annotation Codebook v3 relabelling preserved genuine Ground-Truth documents?",
                "We checked the 997 training queries' own gold source abstracts—which answer their respective questions by construction—under Codebook v3. **958 of 997 (96.1%)** were retained as `ground_truth`. That proves Codebook v3 accurately recognizes genuine answer-bearing studies when present, while applying a rigorous criterion to retrieved abstracts.",
                None
            ),
            (
                57, "Tough Panel Challenge",
                "Could OpenAI API drift across different dates have biased your Stage 4 generations or Stage 5 judgments?",
                "No. All 1,000 Stage 4 answers (`gpt-4o-mini`, temp 0, `seed = 42`) and all 1,000 blinded Stage 5 judgments (`gpt-4o`, temp 0, `seed = 42`) were executed in a single uninterrupted sitting on December 2, 2026 under randomized blind ordering, completely eliminating cross-date API drift.",
                None
            ),
            (
                58, "Core",
                "Why did you use a gated execution protocol (Gate 1 validation check -> Gate 2 Stage 3 rescore -> Stage 4/5 judging)?",
                "Gating enforced strict zero-leakage discipline and prevented wasted API expenditure. Gate 1 verified on validation alone (test untouched) that 512-token BiomedBERT achieved strong discrimination (F1 = 0.7576, AUROC = 0.8808). Gate 2 verified on Stage 2+3 rescoring that the frozen filter genuinely shifted Top-5 contexts (454/500 changed, H3 p < 0.0001) before running 1,000 generations and 1,000 blinded `gpt-4o` judgments.",
                None
            ),
            (
                59, "Technical",
                "How were your reliability checks (`judge_consistency` and `generator_stability`) sampled and executed?",
                "Using fixed seed `42 + 1`, `run_benchmark.py` sampled 50 blinded answers (5% of 1,000) for an independent second `gpt-4o` judging pass to measure judge repeatability (achieving κ = 0.8804), and sampled 20 Treatment queries (4% of 500) for a fresh Stage 4 regeneration + Stage 5 judging pass to measure generator determinism and hallucination-flag stability.",
                None
            ),
            (
                60, "Core",
                "If an external reviewer or our statistician wants to verify every single number from scratch, what exact files do they inspect?",
                "We bundled everything into `documents/statistician_package/Statistician_Submission_Package.zip`: 6 raw unaggregated Codebook v3 CSVs (500 paired queries, 25,000 candidates, 300 human-annotated pairs, 50 judge re-scores, 20 generator regenerations, and the 9-row master summary), exact JSON outputs, all 5 v3 300-DPI figures, and the Python scripts plus SPSS/R commands to reproduce every p-value.",
                None
            ),
        ],
    ),
    (
        "Category 7: Statistical Treatment and Data Analysis (Q61–Q70)",
        [
            (
                61, "Tough Panel Challenge",
                "Chapter 3 mentions BOTH McNemar's test and Wilcoxon signed-rank tables (Tables 6a/6b) for binary outcomes. Which one is actually correct, and does it change your results?",
                "Statistically, **McNemar's test** is the gold-standard test for paired binary (0/1) outcomes (McNemar, 1947), whereas Wilcoxon signed-rank is designed for continuous or ordinal paired differences. Because Chapter 3 contained both specifications, we computed **both** McNemar (Edwards continuity correction for b+c >= 25, exact binomial otherwise) and Wilcoxon signed-rank (Pratt zero-handling, normal approximation with CC) for every binary hypothesis. Both tests reached the **exact same decision on 100% of outcomes**—for example, H1 is p = 1.05 × 10⁻¹² under McNemar and p = 6.31 × 10⁻¹³ under Wilcoxon.",
                "Follow-up: Should we harmonize Chapter 3 to name only one? -> Yes! Our QA audit recommends naming McNemar as primary for binary outcomes and Wilcoxon (Pratt) as a sensitivity cross-check."
            ),
            (
                62, "Core",
                "Why did you use the Edwards continuity correction when discordant pairs b + c >= 25, and exact binomial when b + c < 25?",
                "The chi-square approximation to McNemar's exact binomial distribution becomes reliable around 25 discordant observations (Fleiss, Levin, & Paik, 2003), and Edwards' (1948) continuity correction (`(|b - c| - 1)^2 / (b + c)`) prevents anti-conservative p-values when approximating a discrete distribution with a continuous chi-square curve. Below 25 discordant pairs (such as the stratified 'No' accuracy subgroup, b + c = 7, p = 0.0156), the exact two-sided binomial test avoids approximation error altogether.",
                None
            ),
            (
                63, "Technical",
                "Why did you use a 10,000-flip paired sign-flip permutation test instead of a paired t-test for H3, UCR, and Reranker-Pool HD Density?",
                "Per our Chapter 3 decision rule, we first tested paired differences `D = Control - Treatment` for normality using Shapiro-Wilk at α = 0.05. Normality was decisively rejected for every continuous metric (H3 W = 0.9324, p = 2.93 × 10⁻¹⁴; UCR W = 0.9395, p = 2.17 × 10⁻¹³; Pool HD W = 0.9248, p = 4.08 × 10⁻¹⁵). The paired sign-flip permutation test makes zero normality assumptions while directly testing the exact null hypothesis that swapping Control and Treatment labels within each query has zero effect—yielding p = 0.0001 (the floor of 10,000 flips) on all three, confirmed by Wilcoxon p < 10⁻²⁰.",
                None
            ),
            (
                64, "Technical",
                "Why is Cohen's d_z NOT reported for H3 under v3?",
                "Cohen's d_z (`mean(D) / SD(D)`) is a parametric standardized mean difference paired with the paired t-test under approximate normality. Because Shapiro-Wilk strongly rejected normality (p = 2.93 × 10⁻¹⁴) due to bounded discrete proportions (`0.0, 0.2, 0.4, ...`) and zero-inflation (132 ties), our Chapter 3 protocol reports the exact unstandardized mean difference (**+0.2960**, −61.1% relative) alongside its 10,000-resample 95% percentile bootstrap CI (**[+0.2720, +0.3204]**) and improved/worsened query counts (**351 vs. 17**).",
                None
            ),
            (
                65, "Technical",
                "Why did you bootstrap SOP 1 metrics (TPR, FPR, Precision, F1) by resampling *queries* (N = 500) rather than resampling individual *candidates* (N = 25,000)?",
                "Because the 50 candidates retrieved for a single query are **clustered and non-independent**—they share the same biomedical question and correlated retrieval scores. Naive candidate-level bootstrapping violates independence and produces artificially narrow confidence intervals. Cluster bootstrapping over the 500 queries (10,000 resamples, seed 42; Davison & Hinkley, 1997) yields honest, properly widened 95% CIs.",
                None
            ),
            (
                66, "Core",
                "Why did you report two-tailed p-values even though H1, H2a, H2b, and H3 specify a direction?",
                "Reporting two-tailed p-values at α = 0.05 while also requiring the observed difference to lie in the pre-specified direction is stricter and more conservative than one-tailed testing—effectively protecting against false positives in the opposite direction (which is precisely how we flagged H2b's p = 9.81 × 10⁻¹⁷ as statistically significant in the *wrong* direction -> Not supported).",
                None
            ),
            (
                67, "Tough Panel Challenge",
                "Your test AUROC is 0.8928 and PR-AUC is 0.7369—how should we interpret PR-AUC relative to random guessing?",
                "Because a random classifier's baseline PR-AUC equals the positive class prevalence (0.2586 on the test set), our test PR-AUC of **0.7369** represents **2.85× chance**, confirming strong precision-recall discrimination across operating points (Saito & Rehmsmeier, 2015). Meanwhile, prevalence-invariant **AUROC = 0.8928** (higher than validation's 0.8808) proves robust generalization to unseen biomedical queries.",
                None
            ),
            (
                68, "Technical",
                "How do your bootstrap confidence intervals prove that the H1, H2a, and H3 effects are practically large and not just statistically significant due to N = 500?",
                "Look at the **lower bounds** of our 95% bootstrap CIs (10,000 resamples): H1's 95% CI is **[+0.1540, +0.2600]** (at least a 15.4-point reduction in hallucinations), H2a's is **[+0.2680, +0.3640]** (at least a 26.8-point reduction in HD-induced hallucinations), and H3's is **[+0.2720, +0.3204]** (at least a 27.2-point reduction in HD@Top-5). Every lower bound represents a massive, practically meaningful effect far above zero.",
                None
            ),
            (
                69, "Technical",
                "In SPSS, why might the Wilcoxon `N` of non-zero differences look different from Pratt's zero-method?",
                "Standard SPSS Wilcoxon drops tied zero differences before ranking, whereas Pratt's method (specified in Chapter 3 Table 6b) ranks all N = 500 differences including zeros and then drops the zero ranks from `W+` and `W−`. We documented this explicitly in Section 6 of our Statistician Report, and both zero-handling conventions yield the exact same reject/fail-to-reject conclusions on every hypothesis (for v3, every p-value is below 10⁻¹¹ under both!).",
                None
            ),
            (
                70, "Core",
                "How did you handle the two `[__]` power-analysis placeholders noted on Chapter 3 page 39?",
                "We flagged those two placeholders explicitly in our QA Audit rather than fabricating retrospective power numbers. For the statistician and panel, we note honestly that N = 500 paired queries (1,000 answers) was fixed in advance on practical and API-budget grounds, and with observed v3 discordance (b + c = 205 on H1), N = 500 provides >99% post-hoc power for a 10+ percentage-point effect—as confirmed by our H1 p = 1.05 × 10⁻¹².",
                None
            ),
        ],
    ),
    (
        "Category 8: Results and Discussion (Q71–Q80)",
        [
            (
                71, "Core",
                "Walk us through your headline H1 result in v3—how large is the reduction in real clinical terms?",
                "Under Control (Standard RAG + Reranking), **68.40%** of answers (342 out of 500) contained at least one unsupported or contradicted claim. With SafeMedAI's Stage 2 filter, Hallucination Rate fell to **47.80%** (239 out of 500)—an absolute drop of **20.60 percentage points** and a **30.1% relative reduction** (95% CI [+0.154, +0.260], McNemar b = 154 vs. c = 51, χ² = 50.75, p = 1.05 × 10⁻¹²). Across all atomic claims, Unsupported-Claim Rate dropped **51.2%** (26.59% to 12.97%), with the median answer having **zero** unsupported claims.",
                None
            ),
            (
                72, "Core",
                "Why did H2a (HD-Induced Hallucination Rate) drop even more sharply (−60.5%) than overall H1 (−30.1%)?",
                "Because Stage 2 specifically targets **harmful documents**. Control Top-5 contained 1,212 HD slots across 433/500 queries (86.6% exposed); SafeMedAI slashed HD slots by 61.1% down to 472 (281/500 exposed, completely clearing 156 queries). Consequently, hallucinations directly attributable to an HD in Top-5 dropped in lockstep by **60.5%** (0.5220 to 0.2060, b = 178 vs. c = 20, p = 6.58 × 10⁻²⁹). Overall H1 still includes non-HD hallucinations (extrapolations beyond MD/GD abstracts), which naturally decline more modestly (−30.1%).",
                None
            ),
            (
                73, "Tough Panel Challenge",
                "Even with SafeMedAI, 47.8% of Treatment answers still hallucinated! Doesn't that mean your filter still isn't safe enough?",
                "It shows honestly that pre-reranking filtering is a powerful mitigation layer—cutting hallucinations by nearly a third and HD-induced hallucinations by 61%—but NOT a complete standalone cure. Residual hallucinations in Treatment stem from two measurable sources: (1) 472 HD slots still slipped past τ = 0.32 (27.3% FN rate, accounting for 20.6% HD-induced hallucination), and (2) parametric extrapolation by `gpt-4o-mini` when forced to answer binary questions from neutral MD abstracts (accounting for the remaining ~27.2%). That is why Chapter 5 recommends pairing Stage 2 with explicit abstention and clinical review.",
                None
            ),
            (
                74, "Tough Panel Challenge",
                "Why did your filter block 64.9% of Ground-Truth documents (200 out of 308)? Isn't that an unacceptable false-positive rate?",
                "It is our study's most important architectural diagnosis! Inspecting `03_filter_candidates_v3_n25000.csv` explains exactly why: off-topic `mediocre` documents got median `p_hd = 0.021` (only 12.8% blocked), whereas `ground_truth` got median `p_hd = 0.635`—nearly identical to `harmful` (median `0.694`)! Why? Because both GD and HD are topically rich, claim-bearing abstracts on the exact medical entities of the query, while GD is 6× rarer than HD in training (6.95% vs. 39.21%). Because Stage 2 gated solely on `P(HD) >= 0.32` without consulting `P(GD)`, it sacrificed 200 GDs. Quantifying that exact mechanism gives engineers a direct fix (`P(HD) >= τ AND P(HD) > P(GD)`).",
                "Follow-up: Why didn't you implement that joint rule now and re-run test? -> Because modifying the decision rule after observing test Hit@5 would constitute post-hoc test tuning (data leakage). Freezing it honestly as Recommendation #1 preserves our study's zero-leakage integrity."
            ),
            (
                75, "Tough Panel Challenge",
                "Explain why Answer Accuracy (H2b) dropped from 51.6% to 33.2% under SafeMedAI. Did your filter make the AI dumber?",
                "No—stratifying accuracy by gold label proves the exact opposite! PubMedQA `pqa_artificial` is **95% gold 'yes'** (475 'yes', 25 'no'). Under Control, the generator answered 259 'yes' / 241 'no'. After Stage 2 removed 64.9% of confirming GD abstracts, Treatment received mostly neutral MD abstracts (77.4% of slots). Under our strict binary prompt forbidding 'maybe', the grounded generator refused to confirm a claim without direct evidence and answered `'Decision: no'` conservatively (347 'no' / 153 'yes'). As proof, on true **'no'** queries (n = 25), SafeMedAI **significantly improved accuracy from 48.0% to 76.0% (p = 0.0156, zero regressions)**!",
                None
            ),
            (
                76, "Core",
                "Why did the Stage 3 reranker concentrate harmful documents by 1.87× in Control?",
                "Because `ms-marco-MiniLM-L-6-v2` is trained to maximize lexical and semantic query-passage relevance. Harmful documents share the query's exact disease, drug, gene, or outcome vocabulary, so they routinely outrank off-topic MD abstracts during reranking—causing HD share to climb from 25.86% in the top-50 pool to 30.74% in the top-30 reranker pool and **48.48%** in Control Top-5 (1.87×). Stage 2 broke that enrichment, compressing Treatment Top-5 HD share down to **18.88%** (0.73× pool).",
                None
            ),
            (
                77, "Tough Panel Challenge",
                "Why did Control have a 68.40% Hallucination Rate even though Stage 1 retrieved real PubMed abstracts?",
                "Because under leave-self-out retrieval, the query's own source abstract is excluded and Stage 3 elevated harmful near-miss abstracts into **48.48%** of Control's Top-5 slots (86.6% of Control queries had >= 1 HD). When `gpt-4o-mini` synthesized answers under the strict binary prompt, it incorporated specific claims from those misleading abstracts—producing a 52.20% HD-induced hallucination rate and 68.40% overall hallucination rate.",
                None
            ),
            (
                78, "Tough Panel Challenge",
                "Your human document-label validation FAILED the κ >= 0.80 criterion (κ = 0.2107 against Reviewer A, 0.2971 against Reviewer B). Doesn't that invalidate your study?",
                "No—it sharpens our scope, and the confusion matrix in Table 9b shows a striking asymmetric pattern! First, whenever Model v3 called a document HD, Reviewer A agreed **96.5% (111/115)** of the time and Reviewer B agreed **98.3% (113/115)** of the time! The low kappa occurred because humans labelled **84.0% (252/300)** and **78.3% (235/300)** of pairs HD (versus model v3's 38.3%) under Codebook v3's broad Step 2 rule—meaning Model v3 is actually *conservative* about calling a document harmful. Second, H2b does not depend on document labels at all. Third, we explicitly state that SOP 1, H3, H4, and H2a remain conditional on the high-precision Model v3 label set until Codebook v3 Step 2 is tightened and re-validated to κ >= 0.80.",
                "Follow-up: Why did the two humans themselves only reach κ = 0.5919 despite 87.0% raw agreement? -> That is the classic Cohen's κ prevalence paradox! Because both reviewers placed ~80% of items in the HD class, chance agreement `Pe` rose to 0.6814, mathematically compressing κ = (0.8700 - 0.6814)/(1 - 0.6814) = 0.5919 despite 87% agreement."
            ),
            (
                79, "Core",
                "How reliable was your `gpt-4o` hallucination judge, and what about generator nondeterminism?",
                "`gpt-4o` judge re-scoring comfortably passed our >= 0.80 benchmark at **κ = 0.8804** (94.0% flag agreement, mean |ΔUCR| = 0.0244, n = 50). Generator regeneration at temperature 0 (`seed = 42`, n = 20) showed 90.0% decision agreement and answer-flag κ = 0.5833 (20% flag flip variance)—crucially, both our **+20.6-point H1** and **+31.6-point H2a** reductions decisively surpass that variability floor.",
                None
            ),
            (
                80, "Core",
                "In v3, 51 queries hallucinated under Treatment that did NOT hallucinate under Control (c = 51). Why did Treatment ever worsen a query?",
                "Two natural mechanisms: (1) on ~15%–20% of queries, generator API nondeterminism flips borderline claims even on similar contexts; and (2) on the 55 queries where Stage 2 mistakenly blocked a Ground-Truth document, Treatment lost a directly supporting abstract and had to synthesize an answer from weaker MD passages, occasionally introducing an unsupported inference. Even so, queries improved (b = 154) outnumbered queries worsened (c = 51) by **3 to 1**.",
                None
            ),
        ],
    ),
    (
        "Category 9: Findings and Conclusions (Q81–Q90)",
        [
            (
                81, "Core",
                "In one sentence, what is the single most important conclusion of your entire thesis?",
                "Pre-reranking cross-encoder filtering (`BiomedBERT-base`) decisively reduces harmful document exposure (−61.1%), HD-induced hallucinations (−60.5%), and overall hallucinations (−30.1%, confirmatory H1 p = 1.05 × 10⁻¹²) when harmful distractors are prevalent, but gating on `P(HD)` alone imposes a sharp evidence-retention trade-off (−44.9% Hit@5, −18.4 pts binary accuracy) that future GD-protective rules must resolve.",
                None
            ),
            (
                82, "Core",
                "Summarize the final verdict for all four hypotheses (H1–H4) cleanly.",
                "Across N = 500 held-out test queries (1,000 blinded `gpt-4o` judgments): **H1 (confirmatory) = SUPPORTED** (0.6840 -> 0.4780, −30.1%, p = 1.05 × 10⁻¹²); **H2 = PARTIALLY SUPPORTED** (H2a supported 0.5220 -> 0.2060, −60.5%, p = 6.58 × 10⁻²⁹; H2b not supported overall 0.5160 -> 0.3320, though 'No' accuracy rose 0.4800 -> 0.7600, p = 0.0156); **H3 = SUPPORTED** (0.4848 -> 0.1888, −61.1%, p = 0.0001); **H4 (two-sided) = SUPPORTED in the retention-drop direction** (0.2360 -> 0.1300, p = 5.68 × 10⁻¹²). Both supporting outcomes (UCR −51.2% and Reranker-Pool HD Density −58.0%) were also **SUPPORTED** (p = 0.0001).",
                None
            ),
            (
                83, "Tough Panel Challenge",
                "Isn't having H2 partially supported a weakness? Does it undermine your study's primary goal?",
                "Not at all—our single confirmatory endpoint **H1** passed overwhelmingly (p = 1.05 × 10⁻¹²), as did **H2a** (p = 6.58 × 10⁻²⁹) and **H3** (p = 0.0001). Discovering that raw binary H2b declined on a 95% gold-'yes' benchmark—while true 'No' accuracy significantly *improved* to 76.0% (p = 0.0156) and balanced accuracy rose to 53.5%—is a high-value empirical finding that pinpoints the exact engineering trade-off (GD-protective gating + abstention) needed next.",
                None
            ),
            (
                84, "Core",
                "What does your study contribute to RAG evaluation methodology beyond the SafeMedAI filter itself?",
                "Three generalizable methodological contributions: (1) proving empirically that off-the-shelf relevance rerankers concentrate near-miss biomedical distractors (1.87×) into Top-5; (2) measuring temperature-0 API generator nondeterminism (20% answer-flag flip variance even with `seed = 42`), establishing why claim-level UCR should accompany binary flags; and (3) demonstrating why safety evaluations must jointly report retrieval retention (Hit@5/GTRL) and stratified accuracy alongside hallucination rates.",
                None
            ),
            (
                85, "Core",
                "Why did you conclude that 'whether the 61% safety gain is worth the 45% retention loss is a clinical judgment, not a statistical one'?",
                "Statistics quantifies the exact magnitudes (−61.1% HD exposure, −30.1% hallucination, −44.9% Hit@5, +28.0 pts 'no' accuracy, −20.8 pts 'yes' accuracy). Whether withholding an answer-bearing study to avoid a hallucination is desirable depends on the clinical use case: high-caution patient triage favors abstention over fabrication, whereas systematic literature discovery prioritizes high recall of valid studies.",
                None
            ),
            (
                86, "Tough Panel Challenge",
                "If Stage 3 concentrates harmful documents by 1.87×, why did placing Stage 2 BEFORE Stage 3 still succeed so strongly?",
                "Because `BiomedBERT-base` (512 tokens, AUROC 0.8928) achieved 72.73% harmful recall across the 50-candidate pool—removing 4,702 of 6,465 HDs *before* Stage 3 ever scored them. Deprived of nearly three-quarters of the harmful distractors, Stage 3's final Top-5 HD share dropped from 48.48% down to 18.88% (below the initial 25.86% retrieval pool!), proving pre-reranking filtering decisively counteracts reranker concentration.",
                None
            ),
            (
                87, "Core",
                "How do your results compare to prior literature on biomedical RAG hallucinations?",
                "Our findings corroborate Cuconasu et al. (2024) and Liu et al. (2026) by proving empirically that relevance rerankers concentrate near-miss biomedical distractors and that removing them directly cuts hallucination rates. We extend prior work by evaluating a lightweight, modular 110M-parameter cross-encoder filter without fine-tuning the generator (unlike Yoran et al., 2024) and by quantifying the exact GD collateral cost.",
                None
            ),
            (
                88, "Core",
                "Can your findings generalize to other biomedical datasets (like BioASQ or MedQA) or other LLM generators (like Claude or Llama 3)?",
                "Not automatically—we explicitly scope generalizability in Chapter 5. Our measurements establish proof-of-concept on PubMedQA (`pqa_artificial`), FAISS `MiniLM`, MS MARCO reranking, and `gpt-4o-mini`. Because reranker topical-overlap bias is a general property of relevance cross-encoders, the mechanism likely transfers, but exact effect sizes and optimal thresholds τ must be re-calibrated on each new domain and generator.",
                None
            ),
            (
                89, "Tough Panel Challenge",
                "If a hospital asked to deploy SafeMedAI tomorrow based on your H1 p = 1.05 × 10⁻¹² result, what would you tell them?",
                "We would explicitly advise **not** deploying it yet—as stated in Recommendation #9 and #10 of Chapter 5. Before any clinical use, SafeMedAI requires: (1) replacing `P(HD) >= τ` with a GD-protective rule to recover the 64.9% GD loss, (2) adding an explicit 'insufficient evidence' abstention state, (3) validating both document labels and judge verdicts with practicing clinicians to κ >= 0.80, and (4) prospective evaluation on real clinical queries rather than heuristic `pqa_artificial` items.",
                None
            ),
            (
                90, "Core",
                "What makes Group 7's thesis defense-ready despite having both supported and unsupported outcomes?",
                "Scientific integrity. Every test was pre-specified, zero leakage occurred, all 1,000 answers per run were judged blind, both McNemar and Wilcoxon converged 14/14 times, our confirmatory hypothesis H1 passed decisively under Codebook v3 (p = 1.05 × 10⁻¹²), and every trade-off (H4/H2b) and limitation (human κ = 0.21–0.30, uncollected claim adjudication) is transparently quantified with full CSV reproducibility.",
                None
            ),
        ],
    ),
    (
        "Category 10: Limitations, Recommendations, and Future Improvements (Q91–Q100)",
        [
            (
                91, "Core",
                "What is the single highest-priority engineering fix you would build first in SafeMedAI v2?",
                "A **GD-protective joint decision rule** using the three-class probabilities Stage 2 *already outputs*: block a candidate only when `P(HD) >= τ` **AND** `P(HD) > P(GD)` (or `P(GD) < τ_gd`), calibrated strictly on validation to maximize HD recall subject to `GTRL <= 10%`. Because GD and HD overlap in `P(HD)` while GD carries much higher `P(GD)`, this single change directly targets the 200 GD false positives without requiring new model architecture.",
                None
            ),
            (
                92, "Core",
                "What is the single highest-priority methodological fix before conducting any follow-up study?",
                "Tightening **Annotation Codebook v3 Step 2** and running two iterative human adjudication rounds until both model-vs-human and human-vs-human Cohen's κ exceed 0.80. Currently, Step 2 admits any abstract sharing condition *or* exposure *or* outcome, causing humans to flag ~80% of dense retrieval output harmful; tightening it to require *explicit contradiction or misleading population/intervention mismatch* will make the HD construct clinically sharp and reproducible.",
                None
            ),
            (
                93, "Technical",
                "Why did you recommend adding an explicit 'Insufficient Evidence' abstention option when Chapter 3 enforces binary `'yes'`/`'no'` decisions?",
                "Because forcing a strictly binary `'yes'` or `'no'` choice conflates *absence of confirming evidence* with *factual negation*. When Stage 2 withholds a weak or missing ground-truth abstract, a grounded generator defaults conservatively to `'no'`—penalizing raw accuracy on 95% `'yes'` datasets. Separating an explicit `'Insufficient Evidence'` abstention state from factual `'no'`, and evaluating via risk-coverage curves, lets safety filtering curb hallucinations without misclassifying under-evidenced affirmative queries.",
                None
            ),
            (
                94, "Technical",
                "Could placing the cross-encoder filter AFTER the reranker (post-reranking) outperform pre-reranking?",
                "It is a compelling hypothesis we explicitly recommend testing next! Scoring only the reranker's top 10–15 passages concentrates compute where HDs are already enriched (48.5%) and allows fusing Stage 3's relevance score with Stage 2's `[P(GD), P(HD)]` probabilities in a joint utility score (e.g., `score = rerank_z + α·P(GD) − β·P(HD)`), potentially maintaining the 61% HD reduction while slashing GD loss.",
                None
            ),
            (
                95, "Core",
                "Why was human adjudication of the `gpt-4o` judge's claim verdicts not completed, and how does that limit your conclusions?",
                "Due to the thesis timetable and reviewer workload (each reviewer already spent ~5 hours blindly annotating 300 document pairs), clinician adjudication of claim-level verdicts could not be completed. While `gpt-4o` achieved high internal repeatability (κ = 0.8804–0.8992), reliability measures consistency rather than external accuracy—a judge can be consistently strict or lenient. Because the identical blinded judge scored both Control and Treatment, paired differences remain well-controlled, but absolute hallucination rates require human verification.",
                None
            ),
            (
                96, "Technical",
                "How would you handle the 95% `'yes'` class skew of `pqa_artificial` in future benchmarks?",
                "By evaluating on class-balanced biomedical QA datasets (such as balanced clinical subsets of BioASQ, MedQA, or stratified 50/50 yes/no sampling) and reporting **macro-F1** and **balanced accuracy** (mean of 'yes' accuracy and 'no' accuracy) rather than raw accuracy alone. Notice that under v3, balanced accuracy actually remained stable (Control `(0.5179 + 0.4800)/2 = 0.4990` vs. Treatment `(0.3095 + 0.7600)/2 = 0.5348` — a +3.6 point gain in balanced accuracy!).",
                "Follow-up: Wait—did balanced accuracy actually go UP under SafeMedAI? -> Yes! Control's average of 'yes' (51.8%) and 'no' (48.0%) accuracy was 49.9%, while Treatment's average of 'yes' (31.0%) and 'no' (76.0%) was 53.5%—highlighting how severely the 95% 'yes' skew compressed raw H2b accuracy."
            ),
            (
                97, "Technical",
                "Could contrastive learning or hard-negative mining help `BiomedBERT` separate GD from HD better?",
                "Yes! Standard cross-entropy treats an error confusing GD with HD identically to confusing MD with HD. Training with a **cost-sensitive loss** (penalizing GD -> HD misclassifications 3×–5× more heavily than MD -> HD) or **contrastive PICO-aware supervision** (explicitly aligning Population, Intervention, Comparison, and Outcome spans between query and abstract) directly teaches the encoder the exact boundary between answer-bearing GD and near-miss HD.",
                None
            ),
            (
                98, "Technical",
                "What is the latency and deployment cost of running 512-token `BiomedBERT-base` on 50 candidates per query?",
                "On a mid-range consumer GPU (RTX 4060, `bf16` AMP, batch size 64), scoring 50 query-document pairs takes under ~150 milliseconds—a tiny fraction of Stage 4 LLM generation latency (~1.5–3 seconds)—and incurs zero per-query API fees once trained. On CPU-only servers, distilling `BiomedBERT-base` into a smaller student encoder or scoring only the top 20–30 candidates keeps latency practical.",
                None
            ),
            (
                99, "Core",
                "What specific revisions to Chapters 1–3 still need to be finalized by your team before final binding?",
                "As documented in `Document_Status_and_QA_Audit.docx`, four small housekeeping edits remain in Chapters 1–3: (1) adding the Chapter 2 citations for the 50/30/5 funnel, compact Top-5 context, and empirical F1 thresholding (answering Panel Comment #2); (2) updating Chapter 3 to specify the `[0.01, 0.99]` τ sweep, `BiomedBERT-base`, binary-only Stage 4, and one consistent binary test specification; (3) closing the two `[__]` power-analysis placeholders on Ch. 3 p. 39; and (4) filling in the 5 manual researcher initials/signature fields in Appendix A plus statistician certification.",
                None
            ),
            (
                100, "Core",
                "Looking back at the entire SafeMedAI project, what is the biggest scientific lesson your team learned as computer scientists?",
                "That rigorous experimental discipline pays off doubly: by enforcing zero data leakage, strict 3-seed validation, blinded independent judging (`κ = 0.8804`), and full transparency on both wins and trade-offs, we not only confirmed our primary hypothesis **H1** (−30.1% hallucination, p = 1.05 × 10⁻¹²) and **H2a/H3** (−61% harmful exposure and HD-induced hallucination), but also pinpointed the exact GD-versus-HD probability overlap that guides the next generation of safer biomedical RAG.",
                None
            ),
        ],
    ),
]
