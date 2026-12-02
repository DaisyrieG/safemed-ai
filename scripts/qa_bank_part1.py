"""Categories 1–5 (Q1–Q50) of SafeMedAI's 100 Research Defense Questions & Answers."""

PART1_CATEGORIES = [
    (
        "Category 1: Research Background and Rationale (Q1–Q10)",
        [
            (
                1, "Core",
                "What problem does SafeMedAI solve that standard biomedical RAG does not already address?",
                "Standard biomedical RAG assumes that retrieving and reranking relevant PubMed abstracts automatically prevents LLM hallucination. In reality, relevance-trained cross-encoder rerankers suffer from objective entanglement: they reward topical overlap, which actively elevates topically related but non-answer-bearing or contradictory 'harmful documents' (HDs) into the final Top-5 context—enriching HDs by 1.87× (from 25.86% in the top-50 pool to 48.48% in Control Top-5). SafeMedAI inserts a dedicated pre-reranking cross-encoder filter (Stage 2) specifically trained to screen harmful distractors before reranking.",
                "Follow-up: Why not just improve the LLM prompt to ignore bad documents? -> Prompting alone fails because LLMs struggle to ignore plausible, topically matched passages inside a small context window (Cuconasu et al., 2024; Yoran et al., 2024). Removing harmful passages upstream prevents them from ever entering the generator's context."
            ),
            (
                2, "Core",
                "Why did your group focus specifically on the biomedical domain rather than open-domain QA?",
                "First, biomedical literature expands exponentially and requires precise synthesis of population, intervention, and outcome claims (Jin et al., 2024; He et al., 2025). Second, hallucinations in healthcare carry far higher stakes than open-domain trivia—a wrong direction on a treatment or biomarker claim can mislead clinical reasoning. Third, PubMedQA provides structured biomedical questions paired with peer-reviewed PubMed abstracts and clear reference decisions.",
                None
            ),
            (
                3, "Core",
                "What exactly is a 'Harmful Document' (HD) in your study, and how does it differ from a 'Mediocre Document' (MD)?",
                "Under our three-class taxonomy (Annotation Codebook v3), a Ground-Truth Document (GD) directly states or entails the reference answer for the query's exposure and outcome. A Harmful Document (HD) shares the query's medical condition, exposure, or outcome—making it look highly relevant to a reranker—but addresses the wrong population, wrong comparison, opposite direction, or fails to answer the exact question, creating high hallucination risk. A Mediocre Document (MD) is off-topic or merely peripheral background that does not share the core clinical focus.",
                "Follow-up: Isn't an off-topic MD also unhelpful? -> Unrelated MD passages act as low-risk filler that LLMs largely ignore, whereas near-miss HDs introduce plausible, specific clinical claims that LLMs actively copy into hallucinated answers—which Cuconasu et al. (2024) showed hurts generation more than random noise."
            ),
            (
                4, "Technical",
                "What is 'objective entanglement' in two-stage RAG pipelines?",
                "Objective entanglement occurs when a single scoring model (a relevance reranker trained on MS MARCO) is implicitly expected to fulfill two conflicting goals: maximizing topical similarity and ensuring factual safety. Because near-miss harmful abstracts share the exact disease, drug, or gene tokens of the query, maximizing topical relevance inadvertently maximizes harmful document exposure—confirmed by our Control pipeline enriching HDs from 25.86% in the top-50 pool to 48.48% in Top-5 (1.87×).",
                None
            ),
            (
                5, "Tough Panel Challenge",
                "If RAG was invented to prevent hallucinations, why did your Control RAG system still hallucinate on 68.40% of queries?",
                "Because standard RAG only prevents parametric hallucination when the retrieved Top-5 context actually contains clean, answer-bearing evidence. In our Control pipeline, 48.48% of all Top-5 slots (1,212 of 2,500) were harmful distractors and 86.6% of queries (433 of 500) had at least one HD in Top-5. The generator faithfully synthesized claims from those harmful distractors, producing a 52.20% HD-induced hallucination rate and 68.40% overall hallucination rate.",
                "Follow-up: Does that mean standard RAG is broken? -> It means standard RAG without harmfulness filtering is vulnerable to near-miss literature contamination, especially under leave-self-out retrieval where the exact source abstract is unavailable."
            ),
            (
                6, "Core",
                "Why did you place the filter BEFORE the reranker (pre-reranking) instead of after the reranker?",
                "Placing Stage 2 before Stage 3 follows the Modular RAG paradigm (Gao et al., 2024): it removes harmful documents from the broader 50-candidate retrieval pool before the relevance reranker can promote them into Top-5, while keeping Stage 3's 30-candidate input cap identical across Control and Treatment for strict experimental parity. However, our empirical findings also motivate testing post-reranking or hybrid placement as a top recommendation in Chapter 5.",
                None
            ),
            (
                7, "Core",
                "Why is it significant that you ran the entire pipeline without high-level orchestration frameworks like LangChain?",
                "Writing all five stages directly in Python and PyTorch eliminated hidden prompt wrappers, silent truncation, and non-deterministic defaults. It let us guarantee byte-level Stage 1 candidate parity, exact top-30 reranker caps in both conditions, reproducible seed=42 control, and transparent audit logs of every candidate score and reinstatement.",
                None
            ),
            (
                8, "Tough Panel Challenge",
                "Is your research contribution an algorithm, a model, or an empirical evaluation?",
                "It is a modular architectural intervention paired with a rigorous controlled evaluation framework. We did not pretrain a new foundation model; rather, we formulated a three-class pre-reranking cross-encoder filter decoupled from Stage 3 reranking, proved empirically how rerankers concentrate harmful documents (1.87×–2.86×), demonstrated a 30.1% hallucination reduction under Codebook v3, and quantified the exact safety-versus-retention frontier.",
                None
            ),
            (
                9, "Core",
                "Who benefits directly from the findings of SafeMedAI?",
                "First, NLP and biomedical IR researchers designing safer RAG pipelines gain measured evidence of reranker HD concentration and the safety-vs-retention trade-off. Second, health-informatics engineers gain an open, reproducible benchmark and concrete architectural guidance (GD-protective gating and abstention design). Third, clinicians and regulators gain quantitative proof that retrieval-level metrics alone cannot establish clinical safety.",
                None
            ),
            (
                10, "Tough Panel Challenge",
                "Your title says 'Reducing Harmful Document Exposure'—does your work actually prove it reduces exposure?",
                "Yes, decisively. Across N = 500 unseen test queries under our Chapter 3 Annotation Codebook v3, Stage 2 reduced HD@Top-5 (H3) by 61.1% (from 0.4848 to 0.1888, 351 queries improved vs. 17 worsened, permutation p = 0.0001), completely eliminating harmful documents in 156 of 433 exposed queries and driving a 30.1% relative reduction in overall hallucinations (H1, p = 1.05 × 10⁻¹²) and a 60.5% drop in HD-induced hallucinations (H2a, p = 6.58 × 10⁻²⁹).",
                None
            ),
        ],
    ),
    (
        "Category 2: Research Objectives and Statement of the Problem (Q11–Q20)",
        [
            (
                11, "Core",
                "How do your three Statements of the Problem connect logically to one another?",
                "They form a strict causal chain: SOP 1 asks whether the Stage 2 classifier can detect harmful documents accurately at the candidate level (25,000 candidates). SOP 3 asks whether those removals actually survive Stage 3 reranking to change the final Top-5 context (HD@Top-5 and Hit@5). SOP 2 asks whether that cleaner Top-5 context translates into fewer overall hallucinations (H1), fewer HD-induced hallucinations (H2a), and better accuracy (H2b).",
                None
            ),
            (
                12, "Core",
                "Why does SOP 1 carry no statistical hypothesis test while SOP 2 and SOP 3 do?",
                "SOP 1 evaluates standalone classifier diagnostics (TPR, FPR, Precision, F1, AUROC, PR-AUC) within the Treatment pipeline alone—there is no Control filter to pair against. Therefore, SOP 1 is descriptive with 95% query-level bootstrap confidence intervals, whereas SOP 2 and SOP 3 compare matched Control versus Treatment outcomes on the same 500 queries.",
                None
            ),
            (
                13, "Tough Panel Challenge",
                "Why did you designate H1 as the ONLY confirmatory hypothesis instead of treating all four hypotheses as confirmatory?",
                "Following rigorous experimental design, designating one pre-specified confirmatory endpoint—Overall Hallucination Rate (H1), which directly tests our core clinical claim—controls family-wise Type I error at α = 0.05 without requiring a Bonferroni penalty, while H2–H4 serve as mechanistic and trade-off tests. Importantly, in our v3 run, H1, H2a, H3, and H4 all reached p <= 0.0001 (H1 p = 1.05 × 10⁻¹²), so they would survive even strict Bonferroni correction by orders of magnitude.",
                "Follow-up: Doesn't H2b failing invalidate your main claim? -> No. H1 (confirmatory) was decisively supported, and H2b was explicitly scoped in Chapter 1 as supporting evidence because PubMedQA pqa_artificial is 95% skewed toward 'yes'."
            ),
            (
                14, "Core",
                "Why is H2 formulated as a joint hypothesis requiring BOTH lower HD-induced hallucination (H2a) AND higher Answer Accuracy (H2b)?",
                "Because a naive filter could lower HD-induced hallucinations trivially by deleting useful documents and making the system inaccurate. Pairing H2a with H2b enforces a strict clinical quality bar: H2 is fully supported only if safety improves without hurting accuracy. Because H2a succeeded (−60.5%, p = 6.58 × 10⁻²⁹) while H2b dropped (51.6% to 33.2%), we honestly report H2 as only partially supported.",
                None
            ),
            (
                15, "Core",
                "Why is H4 (GD@Top-5 / Hit@5) a two-sided hypothesis whereas H1, H2a, H2b, and H3 are directional?",
                "Inserting a filter can affect Hit@5 in either direction: removing distracting HDs can promote a buried Ground-Truth document into the Top-5 (improving Hit@5), or false-positive filtering can accidentally block a Ground-Truth document (lowering Hit@5). A two-sided hypothesis tests honestly for either outcome—and under v3 it revealed a highly significant 44.9% drop (0.2360 to 0.1300, p = 5.68 × 10⁻¹²).",
                None
            ),
            (
                16, "Core",
                "What is the difference between Overall Hallucination Rate (H1) and Harmful-Document-Induced Hallucination Rate (H2a)?",
                "H1 flags an answer as hallucinated if ANY atomic factual claim in the answer is UNSUPPORTED or CONTRADICTED by reference evidence—regardless of whether that hallucination came from parametric memory or from a retrieved distractor. H2a is a stricter subset: it flags an answer only when at least one hallucinated claim is explicitly verified in a separate Stage 5 attribution pass to be supported by an HD document in that answer's Top-5 context.",
                None
            ),
            (
                17, "Technical",
                "Why did you include Unsupported-Claim Rate (UCR) and Reranker-Pool HD Density as secondary outcomes?",
                "Because H1 is binary (1 hallucinated claim out of 6 claims triggers the same '1' as 6 out of 6), UCR provides finer continuous claim-level granularity—showing unsupported claims fell 51.2% (0.2659 to 0.1297, median dropping to 0.0000). Reranker-Pool HD Density verifies that Stage 2 actually reduced harmful density inside the 30-document pool entering Stage 3 (0.3074 to 0.1291, −58.0%).",
                None
            ),
            (
                18, "Core",
                "How did your objectives account for ground-truth document preservation?",
                "We measured ground-truth preservation at two levels: at the final-context level via Hit@5 (H4, whether at least one GD reaches Top-5) and at the candidate-pool level via Ground-Truth Retention Loss (GTRL, the fraction of retrieved GD candidates blocked by Stage 2 and not reinstated—measured at 0.6481 under v3).",
                None
            ),
            (
                19, "Tough Panel Challenge",
                "Were all of your stated objectives achieved?",
                "Yes, all four engineering and evaluation objectives were fully executed and answered at N = 500 (25,000 candidates; 1,000 blinded answers per run). Achieving an objective means measuring the system rigorously and honestly—including documenting where H2b declined and where human label validation failed the 0.80 kappa threshold—rather than forcing every metric to look favorable.",
                None
            ),
            (
                20, "Core",
                "Why did you scope the comparison to a single control (Standard RAG + Reranker) instead of benchmarking risk-aware rerankers like CAR or RankRAG?",
                "Our research goal was causal isolation: holding Stage 1, Stage 3, Stage 4, and Stage 5 completely identical so that every measured difference is attributable strictly to inserting Stage 2. Benchmarking alternative reranking architectures like CAR (Song et al., 2026) or RankRAG (Yu et al., 2024) introduces different backbones and is explicitly scoped as future comparative work.",
                None
            ),
        ],
    ),
    (
        "Category 3: Related Literature and Studies (Q21–Q30)",
        [
            (
                21, "Core",
                "How does your theoretical framework build on Lewis et al. (2021) and Gao et al. (2024)?",
                "Lewis et al. (2021) established RAG as a mechanism to ground parametric LLMs in external non-parametric indices. Gao et al. (2024) formalized the evolution from Naive RAG to Advanced and Modular RAG, where specialized standalone modules can be inserted between pipeline stages. SafeMedAI instantiates Modular RAG by introducing an independent safety-filtering stage between retrieval and reranking.",
                None
            ),
            (
                22, "Core",
                "How do Cuconasu et al. (2024) and Liu et al. (2023) justify your Top-5 context size and focus on distracting passages?",
                "Liu et al. (2023, 'Lost in the Middle') showed that LLMs attend unreliably to evidence buried in long contexts, motivating a deliberately compact final context of 5 passages. Cuconasu et al. (2024, 'The Power of Noise') proved that related but non-answer-bearing passages harm generation far more than completely unrelated documents—directly establishing why our Stage 2 filter specifically targets near-miss HDs rather than off-topic MDs.",
                None
            ),
            (
                23, "Technical",
                "How does SafeMedAI relate to Liu et al. (2026) on the 'Hidden Risk of Reranking'?",
                "Liu et al. (2026) demonstrated that relevance reranking can increase hallucination risk by over-promoting topically similar distractors, and proposed modifying the reranker objective via information gain. SafeMedAI empirically confirms their diagnosis in biomedical RAG—measuring 1.87× to 2.86× HD concentration by an MS MARCO reranker—while testing a decoupled modular alternative: leaving the off-the-shelf reranker untouched and screening HDs upstream.",
                None
            ),
            (
                24, "Core",
                "What literature justifies your 50-candidate retrieval, 30-candidate reranker cap, and 5-document final context?",
                "Two-stage retrieval funnels scale from coarse retrieval to fine cross-encoder scoring (Nogueira & Cho, 2019 reranked 1,000 passages; Karpukhin et al., 2020 retrieved 100 and passed 20; Glass et al., 2022 applied retrieve-rerank-generate). The principle is monotonic narrowing to a compact generator context; we instantiated 50 -> 30 -> 5 identically in both conditions so context budget could never confound the comparison.",
                None
            ),
            (
                25, "Tough Panel Challenge",
                "Panel Comment #2: Where did your threshold τ = 0.32 come from? Who said τ should be 0.32, and what literature supports it?",
                "The threshold τ is not borrowed from prior literature because the literature proves it cannot be. Provost and Fawcett (2001) and Lipton et al. (2014) prove that the F1-optimal threshold depends on each classifier's own score distribution and class prevalence, so transferring a constant from another study carries no guarantee. Following Saito and Rehmsmeier (2015) on precision-recall evaluation for imbalanced classes, we swept τ from 0.01 to 0.99 strictly on validation, selected the harmful-class F1 maximum (Seed 42: F1 = 0.7576 at τ = 0.32), and froze it before touching test—while transparently reporting cross-seed threshold spread (0.15, 0.31, 0.32) across a flat validation F1 plateau (0.7557 ± 0.0025).",
                "Follow-up: Why did τ vary from 0.15 to 0.32 across seeds if validation F1 was stable? -> Because the validation F1 curve is broad and flat across [0.15, 0.32]: Seed 44 (τ=0.15) trades slight precision for recall (0.686/0.843) vs. Seed 42 (τ=0.32, 0.709/0.814), both landing at F1 ≈ 0.756."
            ),
            (
                26, "Core",
                "How did FACTSCORE (Min et al., 2023) and Zheng et al. (2023) shape your Stage 5 evaluation?",
                "Min et al. (2023, FACTSCORE) established atomic-claim decomposition as a fine-grained method for measuring factual precision rather than coarse string overlap. Zheng et al. (2023) documented LLM-as-a-Judge biases—especially self-preference when a model judges its own outputs. We therefore decomposed every answer into atomic claims and strictly decoupled the judge (`gpt-4o`) from the generator (`gpt-4o-mini`) under randomized blind coding.",
                None
            ),
            (
                27, "Core",
                "Why did you choose PubMedQA (`pqa_artificial`) over BioASQ or MedQA?",
                "Jin et al. (2019) constructed PubMedQA specifically to test reasoning over PubMed abstracts with structured yes/no/maybe reference answers. While `pqa_labeled` has only 1,000 instances total, `pqa_artificial` provides 211,269 abstracts—enabling a realistic large-scale FAISS corpus, non-overlapping 1,000/250/500 query splits, and rigorous leave-self-out retrieval without corpus overlap.",
                None
            ),
            (
                28, "Technical",
                "How does Gilardi et al. (2023) relate to your LLM-assisted document annotation, and what did your human audit add?",
                "Gilardi et al. (2023) showed LLMs can match or outperform crowd-workers on text annotation under clear rubrics, motivating LLM-assisted labelling across 55,000+ candidate pairs. However, our 300-pair blind human validation added a crucial caveat: even with high harmful-class precision (96.5%–98.3%), model-human agreement failed κ ≥ 0.80 (0.2107 / 0.2971) when the codebook's boundary clause was too broad, reinforcing that LLM annotation must never replace human validation.",
                None
            ),
            (
                29, "Core",
                "How does your study compare with Yoran et al. (2024) and Fang et al. (2024) on noise robustness?",
                "Yoran et al. (2024) and Fang et al. (2024) make RAG robust by fine-tuning the generator LLM itself to resist irrelevant or adversarial passages. That requires modifying expensive generator weights. SafeMedAI tests an orthogonal, lightweight approach: keeping an off-the-shelf API generator frozen and deploying a compact 110M-parameter BiomedBERT filter upstream.",
                None
            ),
            (
                30, "Core",
                "What literature supports your choice of McNemar continuity correction, bootstrap resamples, and Cohen's κ benchmark?",
                "McNemar (1947) is the standard test for paired binary outcomes; Edwards (1948) introduced the continuity correction, and Fleiss, Levin, and Paik (2003) establish the b + c >= 25 cutoff for switching from exact binomial to continuity-corrected chi-square. Efron and Tibshirani (1993) and Davison and Hinkley (1997) ground 10,000 percentile bootstrap resamples. Cohen (1960) and Landis and Koch (1977) ground unweighted Cohen's κ and the >= 0.80 near-perfect agreement threshold.",
                None
            ),
        ],
    ),
    (
        "Category 4: Research Methodology (Q31–Q40)",
        [
            (
                31, "Core",
                "What research design did you use, and why is a within-subject paired design stronger than an independent-groups design here?",
                "We used a controlled within-subject (paired) experimental design where every one of the 500 held-out test queries passed through both Control and Treatment. Pairing eliminates query-difficulty variance—some biomedical questions are inherently harder than others—substantially increasing statistical power and isolating the pure effect of Stage 2.",
                None
            ),
            (
                32, "Tough Panel Challenge",
                "How can the panel be confident that your strong H1 (p = 1.05 × 10⁻¹²), H2a, and H3 results were not achieved through test-set tuning or p-hacking?",
                "Four strict anti-leakage safeguards make test-set tuning impossible: (1) all three BiomedBERT seeds were trained strictly on the training partition (`train_v3.jsonl`, 25,549 pairs); (2) the winning seed (Seed 42) and operating threshold (`τ = 0.32`) were swept and frozen strictly on validation (`val_v3.jsonl`, 5,000 pairs) before any test query was touched; (3) the 500 test queries were scored once, with all 1,000 answers coded and judged blind by `gpt-4o`; and (4) we report every unfavourable finding—H4's 44.9% Hit@5 drop, H2b's raw accuracy decline, and failed human label κ—with full transparency.",
                None
            ),
            (
                33, "Core",
                "How did you prevent data leakage between training, validation, and testing?",
                "Four airtight walls: (1) queries were partitioned once with seed 42 into disjoint 1,000 train / 250 val / 500 test splits; (2) leave-self-out retrieval excluded each query's own source abstract from its 50 candidates; (3) model weights saw only train pairs and threshold τ was swept and frozen strictly on validation pairs; (4) test pairs were scored once after τ was frozen.",
                None
            ),
            (
                34, "Technical",
                "Why did you enforce leave-self-out retrieval when building the 50 candidates per query?",
                "Each PubMedQA question was written directly from a single source abstract. If that source abstract remained in the index, Stage 1 would trivially return it at rank 1 for almost every query, collapsing the realistic retrieval challenge. Removing each query's own source abstract forces the pipeline to find corroborating evidence across the other 211,268 PubMed abstracts.",
                None
            ),
            (
                35, "Core",
                "Explain your blinding procedure in Stage 5. How do you know `gpt-4o` was not biased toward SafeMedAI?",
                "Before Stage 5, `blind()` in `run_benchmark.py` assigned each of the 1,000 answers a random 10-character hexadecimal code, stripped all condition tags ('control' or 'treatment'), saved the mapping separately in `blinding_key.json`, and randomly shuffled the evaluation order. The judge saw only the anonymized answer, reference evidence, and unlabelled context.",
                None
            ),
            (
                36, "Tough Panel Challenge",
                "Your Stage 5 reference evidence included non-harmful (GD + MD) retrieved documents alongside PubMedQA's gold context (`non_harmful` mode). Why did you include MD documents in trusted reference evidence?",
                "Because in biomedical RAG, a Mediocre Document (MD) is still a real, peer-reviewed PubMed abstract that has been explicitly verified as *not harmful*. If the generator faithfully summarizes a true factual finding from a retrieved non-harmful PubMed abstract (which constitutes 77.4% of Treatment Top-5 and 44.6% of Control Top-5), penalizing that grounded claim as a 'hallucination' would be a rubric artefact. Excluding only HD documents from trusted evidence directly tests whether the generator stays grounded in non-harmful literature vs. importing unsupported or HD-induced claims—and we applied the exact same rule symmetrically to both Control and Treatment.",
                None
            ),
            (
                37, "Core",
                "How did you construct the 300-pair human annotation validation sample?",
                "We drew 300 genuine retrieved (query, document) pairs from the training and validation partitions, stratified by retriever rank to cover top, middle, and lower retrieval positions. Two independent reviewers labelled all 300 pairs blind to each other and blind to the labelling model's output, using the exact 14-rule Annotation Codebook v3.",
                None
            ),
            (
                38, "Tough Panel Challenge",
                "How do you know your two human reviewers didn't just copy each other or copy the LLM labels?",
                "Independence is directly verifiable in `04_human_label_validation_n300.csv`: Reviewer A agreed with model v3 on only 155/300 rows (51.7%) and Reviewer B on 176/300 (58.7%), while A and B agreed with each other on 261/300 rows (87.0%, κ = 0.5919) and supplied independent textual rationales for every single row.",
                None
            ),
            (
                39, "Core",
                "Why did training contain 25,549 pairs instead of 27,750 pairs?",
                "Because the full verbatim 14-rule `Annotation_Codebook_v3.md` system prompt is ~1,831 tokens (~USD 0.00023/pair), OpenAI API credits concluded at 25,549 pairs (92.1% of the 27,750 candidate pool). Checking class balance confirmed virtually zero distribution shift against the complete 5,000-pair validation set: Train GD 6.95% / HD 39.21% / MD 53.84% vs. Validation GD 7.72% / HD 38.82% / MD 53.46% (<0.8% difference across every class), providing 10,017 harmful training examples.",
                None
            ),
            (
                40, "Core",
                "What ethical considerations apply to your study?",
                "All data came exclusively from the publicly available, de-identified PubMedQA research benchmark (published PubMed abstracts containing zero patient-identifiable records). No live patients or clinicians were exposed to unverified system outputs, and we explicitly warn in Chapter 5 against clinical deployment without physician oversight and human-validated judges.",
                None
            ),
        ],
    ),
    (
        "Category 5: System Design and Implementation (Q41–Q50)",
        [
            (
                41, "Core",
                "Walk us through the exact data flow of a single query through SafeMedAI.",
                "A biomedical question enters Stage 1 (`all-MiniLM-L6-v2` + FAISS exact inner product over 211,269 abstracts), returning 50 candidates. In Treatment, Stage 2 (`BiomedBERT-base`, 512 tokens) scores all 50 `(query, document)` pairs and outputs 3-class softmax probabilities `[P(GD), P(MD), P(HD)]`. Any document with `P(HD) >= 0.32` is blocked. If fewer than 5 survive, the fallback guard reinstates the lowest-`P(HD)` blocked candidates up to 5. Up to 30 surviving candidates pass to Stage 3 (`ms-marco-MiniLM-L-6-v2`), which selects the Top 5. Stage 4 (`gpt-4o-mini`, temp 0, seed 42) generates a binary `'Decision: yes'` or `'Decision: no'` plus a <=150-word explanation.",
                None
            ),
            (
                42, "Technical",
                "Why did you choose `microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract` as the Stage 2 base encoder?",
                "Two critical reasons. First, architectural independence: `BiomedBERT-base` shares zero weights with the Stage 3 `ms-marco-MiniLM-L-6-v2` reranker, preventing representational coupling between stages. Second, domain specialization: `BiomedBERT-base` is pretrained from scratch strictly on PubMed abstracts, providing deep clinical representations of diseases, drugs, populations, and outcomes—yielding a strong unseen test AUROC of 0.8928.",
                None
            ),
            (
                43, "Technical",
                "Why did you raise `MAX_LENGTH` from 256 tokens to 512 tokens in Stage 2?",
                "PubMed abstracts average ~250–350 tokens plus the query. At 256 tokens, the Conclusions section at the end of an abstract—which is precisely where a study's clinical outcome and direction appear—was frequently truncated! Raising `MAX_LENGTH` to 512 tokens allowed `BiomedBERT-base` to inspect the full query and abstract conclusion jointly.",
                None
            ),
            (
                44, "Technical",
                "Why did you change class weighting from inverse frequency (`1/N_c`) to inverse square-root frequency (`1/sqrt(N_c)`) in v3?",
                "Inverse frequency weighting is aggressive and can over-penalize the minority class (GD = 6.95%) or distort probability calibration when the positive class (HD = 39.21%) is already abundant. Inverse square-root weighting gently balances the 3 classes (`GD 6.95% / HD 39.21% / MD 53.84%`) while preserving smooth, well-calibrated probabilities (yielding 0.8928 AUROC and tight 0.0025 F1 SD across seeds).",
                None
            ),
            (
                45, "Technical",
                "How does your fallback reinstatement guard work, and did it distort your results?",
                "If Stage 2 blocks so many candidates that fewer than 5 survive out of 50, the fallback guard sorts blocked candidates by ascending `P(HD)` and reinstates the lowest-risk ones until exactly 5 documents remain so Stage 4 never receives an empty context. Across all 500 test queries, it activated in only 5 queries (14 candidates total), proving it served cleanly as a safety net rather than driving experimental outcomes.",
                None
            ),
            (
                46, "Technical",
                "Why did Stage 2 still output 3 classes (GD, MD, HD) if the blocking rule only checks `P(HD) >= τ`?",
                "Training a 3-class cross-entropy objective teaches the encoder to distinguish all three semantic roles—answer-bearing (GD), near-miss distractor (HD), and off-topic background (MD)—rather than collapsing GD and MD into a single heterogeneous 'not-harmful' bin. However, our test results revealed a crucial flaw in gating on `P(HD) >= τ` alone: because GD and HD both look topically rich, GD got median `P(HD) = 0.635` and 64.9% were blocked. Utilizing the already-computed `P(GD)` in a joint rule (`P(HD) >= τ AND P(HD) > P(GD)`) is our #1 technical recommendation.",
                None
            ),
            (
                47, "Technical",
                "How did you enforce strict binary decision formatting in Stage 4, and how did you verify conformance?",
                "`generator.py` explicitly instructs `gpt-4o-mini` (`temperature = 0.0`, `seed = 42`) to open every answer with either `'Decision: yes'` or `'Decision: no'` followed by a ≤150-word grounded explanation. An automated post-generation audit across all 1,000 test answers confirmed **100% conformance (0 `'Decision: maybe'` or malformed decisions)**: Control produced 259 `'yes'` / 241 `'no'`, and Treatment produced 153 `'yes'` / 347 `'no'`.",
                None
            ),
            (
                48, "Technical",
                "How did you handle GPU memory constraints and reproducibility during 512-token BiomedBERT training?",
                "We trained with mixed-precision AMP (`bf16`/`fp16`), 10% linear warmup with linear decay, gradient norm clipping (`1.0`), gradient accumulation keeping an identical effective batch size of 32 (`bs=8, accum=4` on Colab T4; `bs=4, accum=8` on local RTX 4060), length-bucketed batching, and CPU best-epoch weight snapshots to prevent T4 OOM errors. Seed 42 (Colab T4), Seed 43 (Colab T4), and Seed 44 (RTX 4060, 27.5 min) produced virtually identical validation F1 (0.7576, 0.7529, 0.7565).",
                None
            ),
            (
                49, "Technical",
                "How does Stage 5's `ClaimJudge` ensure structured, parseable verdicts without regex failures?",
                "`judge.py` uses OpenAI Structured Outputs (`response_format` with strict JSON Schema validation for `BATCH_SCHEMA` and `ATTRIBUTION_SCHEMA`) at `temperature = 0.0` and `seed = 42`. First, `extract_claims()` splits the answer into atomic factual claims (excluding the decision line, hedges, and meta-statements about the documents). Second, `verify_claims_batch()` labels every claim `SUPPORTED`, `UNSUPPORTED`, or `CONTRADICTED`. Third, `attribute_to_harmful()` checks whether any hallucinated claim is entailed by an HD document in Top-5.",
                None
            ),
            (
                50, "Core",
                "How was your codebase tested to ensure there were no silent bugs in the v3 pipeline?",
                "We maintained an automated `pytest` unit test suite (`experiments/tests/test_v3_pipeline.py` plus 6 core test modules—53 total tests passing with 0 failures) verifying 512-token tokenization, multi-seed selection, full 14-rule codebook loading, Control/Treatment label parity during rescoring, `--from-rescore` Stage 1 invariance, deterministic seed propagation, and exact McNemar/permutation math.",
                None
            ),
        ],
    ),
]
