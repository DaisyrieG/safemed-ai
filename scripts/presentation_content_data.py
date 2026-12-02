"""Single source of truth for the SafeMedAI Thesis Defense Presentation
(18 slides across 7 coherent defense sections) feeding BOTH:
  1. documents/WORD/Research_Presentation_Script.docx
  2. documents/SafeMedAI_Thesis_Defense_Presentation.pptx

All numbers, terminology, model descriptions (including BiomedBERT consistency
with Chapters 1-3), and limitations are cross-checked verbatim against
SafeMedAI Chapters 1-5 and raw JSON/CSV experiment outputs.
"""

PRESENTATION_META = {
    "title": "SafeMedAI: Reducing Harmful Document Exposure in Biomedical RAG Using a Pre-Reranking Cross-Encoder Filter",
    "subtitle": "Undergraduate Thesis Defense Presentation — Group 7",
    "authors": [
        "Biso, Erika P.",
        "Busilacan, Althea May T.",
        "Gente, Daisyrie I.",
        "Samson, Christelle Joy A.",
    ],
    "affiliation": "Bachelor of Science in Computer Science\nCollege of Computer and Information Sciences\nPolytechnic University of the Philippines",
    "date": "December 2026",
    "target_duration": "~15.5 Minutes (18 Slides | ~50 Seconds per Slide)",
}

AUDIT_FINDINGS = [
    (
        "Bundled Slide Cues Instead of True Slide-by-Slide Alignment",
        "The previous draft grouped 3 to 6 slides into single narrative blocks with one-line cues, making it "
        "difficult for presenters to coordinate slide clicks and know exactly which figures or tables should "
        "appear on each screen. The improved version specifies Slide Title, concise visual Slide Content, "
        "verbatim Presentation Script, and Important Panel Emphasis individually for all 18 slides."
    ),
    (
        "Unbalanced Pacing and Objectives/SOP Repetition",
        "Separating Objectives and SOP into disconnected sections created redundant opening talk while "
        "cramming all six empirical findings (SOP 1, SOP 3, H4 trade-off, H1, H2a, H2b, Judge κ, and Human κ) "
        "into a rushed 4-minute block. The revised 7-section flow pairs Objectives with SOP/Hypotheses cleanly "
        "and gives Context Purity, Answer Reliability, and Reliability/Limitations dedicated visual space."
    ),
    (
        "BioMedBERT Alignment With Chapters 1–3",
        "The earlier draft implied BiomedBERT was pre-specified inside Chapter 1 Objectives. In the finalized "
        "thesis, Chapters 1–3 defined Stage 2 architecturally as a fine-tuned three-class cross-encoder while "
        "fixing all-MiniLM-L6-v2, MS MARCO MiniLM, and GPT-4o-mini for Stages 1, 3, and 4; BiomedBERT "
        "(512 tokens) was selected to instantiate Stage 2 during implementation. The revised slides and script "
        "state this distinction clearly and consistently."
    ),
    (
        "Technical Jargon, Internal Labels, and Uncited References",
        "The previous script used internal developer labels ('Codebook v3', 'Model v3', raw filenames such as "
        "'rq1_confusion_v3.png') and cited two papers absent from Chapters 1–3 References. The upgraded script "
        "translates every technical and statistical concept into plain academic language understandable by "
        "non-programming panelists and references only verified thesis citations."
    ),
    (
        "Incomplete Transparency on Uncollected Human Claim Adjudication & Minor Rounding Drift",
        "The previous draft omitted disclosing that the planned 200-answer human claim adjudication was not "
        "completed within the study timeline, rounded GD median P(HD) to 0.635 (exact: 0.6309) and Balanced "
        "Accuracy to 49.9%/53.5% (exact: 49.89%/53.47%), and wrote P(HD) >= tau instead of the exact rule "
        "P(HD) > 0.32. Every value and disclosure now matches Chapters 4 and 5 exactly."
    ),
]

OUTLINE_ROWS = [
    ["1. Introduction & Research Problem", "Presenter 1 (Biso, E. P.)", "Slides 1–3", "2.0 min", "Biomedical literature overload, RAG hallucinations, and why relevance rerankers amplify harmful look-alike abstracts 1.87×"],
    ["2. Objectives, Scope & Research Questions", "Presenter 1 (Biso, E. P.)", "Slides 4–5", "2.0 min", "Clear mapping from General/Specific Objectives and Scope to SOP 1–3 and Hypotheses H1–H4"],
    ["3. Methodology & Controlled Design", "Presenter 2 (Busilacan, A. M. T.)", "Slides 6–8", "3.0 min", "Control vs. Treatment 5-stage parity, BiomedBERT Stage 2 realization, blinded GPT-4o judging, and matched-pairs statistics"],
    ["4. Results: Filter Detection & Context Purity", "Presenter 3 (Gente, D. I.)", "Slides 9–11", "3.0 min", "SOP 1 (TPR 72.73%, AUROC 0.8928) + SOP 3 (H3 HD@Top-5 −61.06%; H4 Hit@5 retention trade-off)"],
    ["5. Results: Answer Reliability & Accuracy", "Presenter 3 (Gente, D. I.)", "Slides 12–14", "3.0 min", "SOP 2 headline proof (H1 −30.12%, H2a −60.54%, UCR −51.24%) + transparent stratified explanation of H2b"],
    ["6. Reliability Audits & Study Limitations", "Presenter 4 (Samson, C. J. A.)", "Slide 15", "1.5 min", "Judge κ = 0.8804 (PASS), 3-seed stability, honest disclosure of 300-pair human κ and uncollected claim adjudication"],
    ["7. Synthesis, Conclusions & Recommendations", "Presenter 4 (Samson, C. J. A.)", "Slides 16–18", "2.0 min", "Master verdict scorecard, 4 core conclusions, 4 concrete future upgrades (GD-protective gating & abstention), Q&A"],
]

PLAIN_GLOSSARY = [
    ("Bi-Encoder vs. Cross-Encoder", "A bi-encoder (Stage 1) reads the question and each article separately to search 211,000 abstracts quickly. A cross-encoder (Stage 2 and Stage 3) reads the question and one article side by side word-for-word, enabling deeper judgment on a smaller shortlist."),
    ("Harmful Document (HD)", "An abstract that shares medical keywords with the question—looking relevant to a search engine—yet contradicts the true conclusion or studies a mismatched population or intervention, tempting the AI into a false medical claim."),
    ("Decision Threshold (τ = 0.32)", "The pre-frozen risk cutoff chosen strictly on validation data: any candidate assigned more than a 32% chance of being harmful is removed before reranking."),
    ("AUROC (0.8928)", "Measures overall sorting power across all cutoffs: if you randomly pick one harmful article and one safe article, our filter assigns a higher risk score to the harmful article nearly 9 times out of 10."),
    ("McNemar's Test (Matched Pairs)", "Because both Control and Treatment answered the exact same 500 questions, McNemar's test compares only the queries where the two pipelines disagreed—counting how many answers improved (b) versus worsened (c)."),
    ("Sign-Flip Permutation & Wilcoxon (Pratt)", "Distribution-free statistical tests used when continuous paired differences (like HD@Top-5 and UCR) are not bell-shaped (confirmed by Shapiro–Wilk p < 10^-12). Both tests produced 100% agreement with McNemar across every hypothesis."),
    ("Balanced Accuracy", "The simple 50/50 average of 'Yes' accuracy and 'No' accuracy. Because 95% of test queries had a 'Yes' label, raw accuracy hides gains on 'No' questions; Balanced Accuracy neutralizes that skew."),
    ("Cohen's Kappa (κ) & Prevalence Paradox", "Measures agreement between raters beyond random chance. When two human reviewers label ~80% of items into one class, chance agreement becomes very high (68.14%), mathematically compressing κ (0.5919) even when raw agreement is 87.00%."),
]

SLIDES = [
    # -------------------------------------------------------------------------
    # SECTION 1: INTRODUCTION & RESEARCH PROBLEM (Slides 1-3)
    # -------------------------------------------------------------------------
    {
        "num": 1,
        "section": "Section 1: Introduction & Research Problem",
        "presenter": "Presenter 1 — Biso, Erika P.",
        "duration": "0.5 min",
        "layout": "title",
        "title": "SafeMedAI: Reducing Harmful Document Exposure in Biomedical RAG Using a Pre-Reranking Cross-Encoder Filter",
        "visual_points": [
            "Title: SafeMedAI: Reducing Harmful Document Exposure in Biomedical RAG Using a Pre-Reranking Cross-Encoder Filter",
            "Researchers (Group 7): Erika P. Biso, Althea May T. Busilacan, Daisyrie I. Gente, Christelle Joy A. Samson",
            "Program & Institution: BS in Computer Science — College of Computer and Information Sciences, Polytechnic University of the Philippines",
            "Date: Thesis Defense Presentation (December 2026)",
        ],
        "script": (
            "Good morning, esteemed members of the defense panel, faculty advisers, and guests. We are Group 7 "
            "from the College of Computer and Information Sciences at the Polytechnic University of the "
            "Philippines. Today, we are pleased to present our undergraduate thesis entitled: SafeMedAI: "
            "Reducing Harmful Document Exposure in Biomedical Retrieval-Augmented Generation Using a "
            "Pre-Reranking Cross-Encoder Filter. Over the next fifteen minutes, we will walk you through the "
            "clinical problem our study addresses, our controlled experimental design across 500 biomedical "
            "research questions, our verified statistical findings—including both decisive breakthroughs and "
            "honest trade-offs—and our evidence-based recommendations."
        ),
        "emphasis": (
            "Establish calm academic confidence immediately. Make clear that SafeMedAI is a controlled, "
            "reproducible empirical investigation—not merely a software prototype."
        ),
    },
    {
        "num": 2,
        "section": "Section 1: Introduction & Research Problem",
        "presenter": "Presenter 1 — Biso, Erika P.",
        "duration": "0.75 min",
        "layout": "cards_3",
        "title": "Background: Why Biomedical AI Needs Safer Evidence Retrieval",
        "visual_points": [
            "Literature Overload: PubMed exceeds 36 million articles and adds over 1 million new publications annually (Jin et al., 2024).",
            "LLM Hallucination Risk: Standalone language models rely on static memory and generate fluent yet factually incorrect medical claims (Huang et al., 2024).",
            "Standard RAG Fix—and Its Blind Spot: Retrieval-Augmented Generation (RAG) grounds answers in retrieved abstracts, yet misleading retrieved documents still trigger retrieval-induced hallucinations (Niu et al., 2024).",
        ],
        "script": (
            "In biomedical research and clinical inquiry, trustworthy answers depend directly on peer-reviewed "
            "scientific literature. Yet PubMed alone now hosts more than 36 million articles and adds over one "
            "million publications every year, making manual literature synthesis increasingly difficult. Large "
            "Language Models can summarize biomedical text in seconds, but when they rely solely on memorized "
            "parameters, they frequently produce hallucinations—plausible-sounding medical statements that are "
            "unsupported by or contradict scientific evidence. To address this, modern systems adopt "
            "Retrieval-Augmented Generation, or RAG, which retrieves relevant abstracts from a literature "
            "database and instructs the language model to answer strictly from those retrieved passages. "
            "However, grounding a model in retrieved documents only works if the retrieved documents themselves "
            "are safe and factually aligned with the question."
        ),
        "emphasis": (
            "Help non-technical panelists understand RAG in one sentence: like giving a clinician five printed "
            "journal abstracts before asking them to answer a question—if those abstracts are misleading, even "
            "a careful reader will reach the wrong conclusion."
        ),
    },
    {
        "num": 3,
        "section": "Section 1: Introduction & Research Problem",
        "presenter": "Presenter 1 — Biso, Erika P.",
        "duration": "0.75 min",
        "layout": "comparison_problem",
        "title": "The Core Problem: Relevance Rerankers Amplify Harmful Documents",
        "visual_points": [
            "Ground-Truth (GD): Directly and factually supports the correct clinical answer.",
            "Mediocre (MD): Neutral or peripheral background; neither confirms nor actively misleads.",
            "Harmful (HD): Shares high medical keyword overlap with the query yet contradicts the answer or describes a mismatched population or intervention.",
            "Measured Vulnerability (Control Pipeline): Standard RAG's relevance reranker amplified HD share 1.87×—from 25.86% in initial retrieval to 48.48% in the Top-5 context (86.60% of queries exposed).",
        ],
        "script": (
            "When a biomedical search engine retrieves 50 candidate abstracts for a clinical question, those "
            "abstracts fall into three distinct categories. Ground-Truth Documents directly support the correct "
            "answer. Mediocre Documents offer neutral background without pushing toward a false claim. Harmful "
            "Documents are the hidden trap: they mention the exact same disease, drug, or gene as the user's "
            "question—so standard search tools consider them highly relevant—yet they contradict the true "
            "conclusion or study an incompatible patient group or treatment. Because standard rerankers are "
            "trained strictly for topical similarity rather than factual safety, they actively push these "
            "deceptive look-alike abstracts to the top. In fact, in our own unfiltered Control pipeline, the "
            "standard relevance reranker nearly doubled harmful document concentration by 1.87 times—from 25.86 "
            "percent in initial retrieval to 48.48 percent in the final five documents, exposing 86.6 percent "
            "of all test queries to harmful evidence. That exact vulnerability defines our research objectives."
        ),
        "emphasis": (
            "Highlight the 1.87× amplification finding early—it proves empirically why relevance reranking "
            "alone cannot prevent retrieval-induced hallucinations."
        ),
    },

    # -------------------------------------------------------------------------
    # SECTION 2: OBJECTIVES, SCOPE & RESEARCH QUESTIONS (Slides 4-5)
    # -------------------------------------------------------------------------
    {
        "num": 4,
        "section": "Section 2: Objectives, Scope & Research Questions",
        "presenter": "Presenter 1 — Biso, Erika P.",
        "duration": "1.0 min",
        "layout": "two_col_obj",
        "title": "Research Objectives and Scope Boundaries",
        "visual_points": [
            "General Objective: Develop, implement, and evaluate a modular Pre-Reranking Cross-Encoder Filter (SafeMedAI) that removes harmful documents before reranking to mitigate biomedical RAG hallucinations.",
            "Specific Objective 1: Quantify isolated Stage 2 classification accuracy, error patterns, and multi-seed stability across 25,000 unseen PubMedQA candidates.",
            "Specific Objective 2: Test whether adding Stage 2 significantly reduces Overall Hallucination Rate and HD-Induced Hallucinations while evaluating Answer Accuracy across 500 paired queries.",
            "Specific Objective 3: Measure how Stage 2 reshapes final Top-5 context composition (harmful exposure and ground-truth retention) alongside reliability audits.",
            "Scope: PubMedQA (pqa_artificial), fixed off-the-shelf Stages 1, 3, and 4; single control baseline; research prototype (not clinically validated for medical decisions).",
        ],
        "script": (
            "Our general objective was to develop, implement, and evaluate SafeMedAI—a modular Pre-Reranking "
            "Cross-Encoder Filter positioned between first-stage retrieval and relevance reranking—to screen "
            "out harmful biomedical abstracts before they reach the reranker and generator. Specifically, we "
            "pursued three measurable objectives: first, to profile the isolated classification performance and "
            "stability of the proposed filter across 25,000 unseen test candidates; second, to determine in a "
            "strictly controlled paired experiment whether adding the filter significantly lowers answer-level "
            "hallucinations and harmful-document-induced hallucinations while assessing decision accuracy; and "
            "third, to measure how the filter transforms the final five-document context in terms of harmful "
            "exposure and ground-truth retention. To isolate the contribution of the filter cleanly, our scope "
            "fixed established off-the-shelf models for retrieval, reranking, and generation on the PubMedQA "
            "dataset, and we state clearly that SafeMedAI is an experimental research prototype rather than a "
            "clinically certified medical tool."
        ),
        "emphasis": (
            "Notice how cleanly fixing Stages 1, 3, and 4 isolates Stage 2 as the sole experimental variable, "
            "matching Chapter 1 Scope and Limitations."
        ),
    },
    {
        "num": 5,
        "section": "Section 2: Objectives, Scope & Research Questions",
        "presenter": "Presenter 1 — Biso, Erika P.",
        "duration": "1.0 min",
        "layout": "table_sop",
        "title": "Statements of the Problem and Pre-Specified Hypotheses",
        "table_headers": ["SOP", "Research Focus", "Hypothesis", "Pre-Specified Direction & Role"],
        "table_rows": [
            ["SOP 1", "Isolated Stage 2 filter detection (TPR, FPR, Precision, F1; AUROC, PR-AUC)", "Descriptive only", "No hypothesis test; 95% query-clustered bootstrap CIs"],
            ["SOP 2a", "Overall Hallucination Rate (Control vs. Treatment)", "H1 (Primary)", "Treatment < Control (Single confirmatory endpoint; α = 0.05)"],
            ["SOP 2b–c", "HD-Induced Hallucination Rate & Binary Answer Accuracy", "H2 (Composite)", "H2a: Lower HDIHR AND H2b: Higher Accuracy (both must hold)"],
            ["SOP 3a", "Final Context Harmful Exposure (HD@Top-5)", "H3", "Treatment < Control (plus supporting UCR & Reranker-Pool HD)"],
            ["SOP 3b", "Ground-Truth Retention (GD@Top-5 / Hit@5)", "H4", "Two-sided: Treatment differs from Control in either direction"],
        ],
        "visual_points": [
            "SOP 1 (Descriptive): TPR, FPR, Precision, F1-score, AUROC, PR-AUC on N = 25,000 test candidates.",
            "SOP 2 (H1 & H2): H1 Overall Hallucination Rate designated as the single confirmatory primary endpoint; H2 requires lower HDIHR (H2a) AND higher Accuracy (H2b).",
            "SOP 3 (H3 & H4): H3 predicts lower HD@Top-5; H4 is two-sided, testing whether Ground-Truth Retention (Hit@5) shifts in either direction.",
        ],
        "script": (
            "These objectives map directly onto our three Statements of the Problem and four pre-specified "
            "hypotheses. Statement of the Problem 1 is descriptive-evaluative and asks how accurately the "
            "proposed filter detects harmful candidates in terms of recall, false positive rate, precision, "
            "and F1-score. Statement of the Problem 2 compares Standard RAG with and without the filter on "
            "downstream answer quality: Hypothesis 1 predicts a significantly lower Overall Hallucination Rate "
            "and was pre-specified as our single confirmatory primary endpoint at alpha equals 0.05, while "
            "Hypothesis 2 is a joint hypothesis requiring both lower Harmful-Document-Induced Hallucinations "
            "and higher binary Answer Accuracy. Finally, Statement of the Problem 3 inspects the five documents "
            "passed to the generator: Hypothesis 3 predicts lower harmful exposure, and Hypothesis 4 is a "
            "two-sided test examining whether Ground-Truth Retention changes significantly in either direction. "
            "To explain our controlled implementation and statistical methodology, I now turn the floor to "
            "Althea."
        ),
        "emphasis": (
            "Highlight H1 as the single pre-specified confirmatory endpoint and H4 as explicitly two-sided—this "
            "protects statistical rigor and explains why H4 is reported as supported in the retention-drop direction."
        ),
    },

    # -------------------------------------------------------------------------
    # SECTION 3: METHODOLOGY & CONTROLLED EXPERIMENTAL DESIGN (Slides 6-8)
    # -------------------------------------------------------------------------
    {
        "num": 6,
        "section": "Section 3: Methodology & Controlled Experimental Design",
        "presenter": "Presenter 2 — Busilacan, Althea May T.",
        "duration": "1.0 min",
        "layout": "architecture",
        "title": "Controlled Five-Stage Architecture: Control vs. Treatment Parity",
        "visual_points": [
            "Stage 1 Retriever (Shared): all-MiniLM-L6-v2 + FAISS over 211,269 PubMedQA abstracts → identical Top-50 candidates per query.",
            "Stage 2 Pre-Reranking Filter (Treatment Only): Fine-tuned BiomedBERT cross-encoder screens all 50 candidates, removes P(HD) > 0.32, and activates Safety Fallback Guard only if fewer than 5 survive.",
            "Stage 3 Reranker (Shared): Off-the-shelf MS MARCO MiniLM scores up to 30 candidates in BOTH conditions → selects final Top-5.",
            "Stage 4 Generator (Shared): GPT-4o-mini (temp = 0, seed = 42, identical evidence-only binary yes/no prompt, ≤150 words; 0 'maybe' outputs).",
            "Stage 5 Judge (Shared Evaluation): Anonymized, shuffled GPT-4o ClaimJudge evaluates all 1,000 answers blindly.",
        ],
        "script": (
            "Thank you, Erika. To test whether pre-reranking filtering truly causes lower hallucination rather "
            "than differences in model choice, we built a custom five-stage Python pipeline with strict Control-"
            "versus-Treatment parity. Every one of our 500 held-out test queries starts at the exact same Stage "
            "1 retriever—all-MiniLM-L6-v2 searching 211,269 pooled PubMed abstracts—producing the exact same 50 "
            "initial candidates. In the Control branch, representing Standard RAG, the top 30 candidates go "
            "straight to the off-the-shelf MS MARCO MiniLM reranker, which picks the top five abstracts for "
            "GPT-4o-mini to answer. In the Treatment branch, representing SafeMedAI, those same 50 candidates "
            "first pass through our Stage 2 Pre-Reranking Cross-Encoder Filter, which removes any abstract "
            "whose harmful probability exceeds 0.32 before passing up to 30 surviving passages to the identical "
            "reranker and generator. A Safety Fallback Guard guarantees at least five passages if screening is "
            "ever too strict. Thus, Stage 2 is the sole difference between the two pipelines."
        ),
        "emphasis": (
            "Panelists love clean experimental control: emphasize identical 50 initial candidates, identical "
            "30-doc reranker cap, identical Stage 3 reranker, and identical Stage 4 prompt/temperature."
        ),
    },
    {
        "num": 7,
        "section": "Section 3: Methodology & Controlled Experimental Design",
        "presenter": "Presenter 2 — Busilacan, Althea May T.",
        "duration": "1.0 min",
        "layout": "two_col_method",
        "title": "Stage 2 Implementation (BiomedBERT) and Zero-Leakage Protocol",
        "visual_points": [
            "Consistent Model Realization: Chapters 1–3 defined Stage 2 architecturally as a fine-tuned 3-class cross-encoder; during implementation, we instantiated Stage 2 using BiomedBERT (microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract) with a 512-token window to read full abstracts.",
            "Strict Component Boundaries: BiomedBERT was used ONLY in Stage 2—never in Stage 1 (MiniLM), Stage 3 (MS MARCO MiniLM), or Stage 4 (GPT-4o-mini).",
            "Disjoint Data Partitions (seed = 42): 25,549 training pairs | 5,000 validation pairs | 25,000 unseen test pairs (500 queries: 475 'Yes' [95.0%], 25 'No' [5.0%]).",
            "No Test-Set Peeking: Fine-tuned across 3 random seeds (42, 43, 44) with square-root class weighting; Seed 42 (Epoch 2, τ = 0.32) was selected strictly on validation F1 and frozen before testing.",
        ],
        "script": (
            "Let us highlight two critical methodological safeguards. First, regarding model consistency: "
            "Chapters 1 through 3 specified Stage 2 architecturally as a fine-tuned three-class cross-encoder "
            "classifier trained with class-weighted loss across three random seeds without locking in a single "
            "encoder checkpoint. During implementation, we instantiated Stage 2 with BiomedBERT—a domain-"
            "pretrained biomedical transformer—configured with a 512-token input capacity so it could read "
            "complete medical abstracts including their clinical results without cutting off the ending. "
            "BiomedBERT was used strictly for Stage 2 and did not alter Stages 1, 3, or 4. Second, to prevent "
            "data leakage, all queries were split cleanly with a fixed random seed into 25,549 training pairs, "
            "5,000 validation pairs, and 500 held-out test queries containing 25,000 candidates. We trained "
            "three independent seeds, selected Seed 42 and its 0.32 decision cutoff strictly on validation "
            "F1-score, and froze the entire system before running the 500 test queries once."
        ),
        "emphasis": (
            "Directly addresses any panel question about BioMedBERT consistency with Chapters 1–3 and proves "
            "zero threshold hacking or test-set contamination."
        ),
    },
    {
        "num": 8,
        "section": "Section 3: Methodology & Controlled Experimental Design",
        "presenter": "Presenter 2 — Busilacan, Althea May T.",
        "duration": "1.0 min",
        "layout": "two_col_stats",
        "title": "Blinded Evaluation Protocol and Matched-Pairs Statistical Plan",
        "visual_points": [
            "Stage 5 Blinded ClaimJudge (GPT-4o): All 1,000 answers (500 Control, 500 Treatment) stripped of labels, assigned random codes, and scored in shuffled order.",
            "Two-Pass Scoring: Pass 1 decomposes answers into atomic factual claims verified against reference evidence (Overall Hallucination & UCR); Pass 2 checks whether hallucinated claims came from HD passages in Top-5 (HDIHR).",
            "Matched-Pairs Binary Tests (H1, H2a, H2b, H4): McNemar's test (Edwards continuity correction / exact binomial) cross-checked with Paired Wilcoxon Signed-Rank Test (Pratt's zero-method).",
            "Matched-Pairs Continuous Tests (H3, UCR, Pool HD): Shapiro–Wilk normality test → 10,000-flip sign-flip permutation test + confirmatory Wilcoxon (Pratt), all two-sided at α = 0.05 (power > 0.95; min n = 194 vs. N = 500).",
        ],
        "script": (
            "To measure hallucinations fairly without human or system bias, all 1,000 generated answers—500 "
            "from Control and 500 from Treatment—were stripped of their pipeline identities, assigned random "
            "codes, shuffled, and evaluated blindly by an independent judge model, GPT-4o. In its first pass, "
            "the judge broke every answer into individual factual claims and verified each claim against the "
            "reference evidence; in a separate second pass, it checked whether any hallucinated claim was "
            "directly backed by a harmful document in that answer's prompt. Because both pipelines answered "
            "the exact same 500 questions—well above the 194 queries required by our power analysis—every "
            "comparison was analyzed as matched pairs at alpha equals 0.05. Binary outcomes used McNemar's "
            "test, continuous outcomes underwent Shapiro–Wilk normality checks followed by 10,000-flip "
            "permutation tests, and every single hypothesis was cross-checked with the Paired Wilcoxon "
            "Signed-Rank Test using Pratt's zero-method. To present our experimental findings, I now hand the "
            "floor to Daisyrie."
        ),
        "emphasis": (
            "Explain plainly why matched-pairs tests are superior to independent-group tests: comparing the "
            "two pipelines on the exact same 500 clinical questions eliminates question-difficulty noise."
        ),
    },

    # -------------------------------------------------------------------------
    # SECTION 4: RESULTS — FILTER DETECTION & CONTEXT PURITY (Slides 9-11)
    # -------------------------------------------------------------------------
    {
        "num": 9,
        "section": "Section 4: Experimental Results — Filter Detection & Context Purity",
        "presenter": "Presenter 3 — Gente, Daisyrie I.",
        "duration": "1.0 min",
        "layout": "fig_right",
        "figure": "fig09_filter_confusion_matrix.png",
        "title": "SOP 1 Results: Stage 2 Filter Detection Performance (N = 25,000)",
        "visual_points": [
            "TPR (Recall): 72.73% [70.58%, 74.81%] — 4,702 of 6,465 HD blocked.",
            "FPR: 13.70% [12.43%, 15.02%] — 86.30% of non-HD preserved.",
            "Precision: 64.93% | Harmful F1: 68.61% | PR-AUC: 0.7369 (2.85× chance).",
            "AUROC: 0.8928 (exceeding 0.8808 validation AUROC — zero overfitting).",
            "3-Seed Stability (Val): F1 = 0.7557 ± 0.0025 | AUROC = 0.8788 ± 0.0024.",
            "Key Pattern: Mediocre blocked only 12.84% (median P(HD) = 0.0214), whereas rare Ground-Truth blocked 64.94% (200/308; median 0.6309 vs. HD 0.6941).",
        ],
        "script": (
            "Thank you, Althea. Starting with Statement of the Problem 1, our three BiomedBERT training seeds "
            "converged tightly on validation data, averaging an F1-score of 0.7557 with a standard deviation "
            "of just 0.0025. When frozen Seed 42 was evaluated once on the 25,000 unseen test candidates at "
            "threshold 0.32, it caught 72.73 percent of all harmful documents—4,702 out of 6,465—while keeping "
            "86.30 percent of non-harmful passages intact, achieving a precision of 64.93 percent, an F1-score "
            "of 68.61 percent, and an AUROC of 0.8928. In everyday terms, an AUROC of 0.8928 means that given "
            "one harmful article and one safe article at random, our filter ranks the harmful one as riskier "
            "nearly nine times out of ten. Fallback reinstatement activated in only 5 of 500 queries. However, "
            "disaggregating the false positives uncovered one vital pattern: neutral Mediocre abstracts were "
            "cleanly spared at just 12.84 percent blocked, whereas rare Ground-Truth abstracts—which also make "
            "direct clinical claims—were over-blocked at 64.94 percent."
        ),
        "emphasis": (
            "Highlight BOTH strengths (AUROC 0.8928 higher on unseen test than validation; near-zero seed variance) "
            "and the exact diagnostic root cause of later GD retention loss (GD median P(HD) 0.6309 vs. HD 0.6941)."
        ),
    },
    {
        "num": 10,
        "section": "Section 4: Experimental Results — Filter Detection & Context Purity",
        "presenter": "Presenter 3 — Gente, Daisyrie I.",
        "duration": "1.0 min",
        "layout": "fig_right",
        "figure": "fig13_continuous_context_ucr.png",
        "title": "SOP 3 Results: Slashing Harmful Context Exposure (H3) & Unsupported Claims",
        "visual_points": [
            "Top-5 Context Changed: 454 of 500 queries (90.80%) altered by Stage 2.",
            "Reranker-Pool HD Density: 0.3074 → 0.1291 (−58.00% rel., perm. p = 0.0001; Wilcoxon p = 1.92 × 10^-80).",
            "H3 — Final Context HD@Top-5: 0.4848 → 0.1888 (−61.06% rel.; median 0.4000 → 0.2000; 351 improved vs. 17 worsened; p = 0.0001) → SUPPORTED.",
            "Complete Clearance: 156 of 433 contaminated queries (36.03%) cleared to 0% harmful documents.",
            "Claim-Level UCR: 0.2659 → 0.1297 (−51.24% rel.; median dropped from 0.2111 to 0.0000; p = 0.0001) → SUPPORTED.",
        ],
        "script": (
            "Turning to Statement of the Problem 3, Stage 2 actively reshaped the final five-document prompt in "
            "90.8 percent of our test queries. Because Shapiro–Wilk tests rejected normality across all three "
            "continuous outcomes, we applied our pre-specified 10,000-flip permutation tests alongside Wilcoxon "
            "confirmation. First, harmful density entering the 30-document reranker pool fell by 58.0 percent. "
            "Second, for Hypothesis 3, final harmful exposure in the Top-5 context dropped by 61.06 percent "
            "relative—from 48.48 percent under Standard RAG down to 18.88 percent under SafeMedAI, with 351 "
            "queries improving against only 17 worsening—a twenty-to-one advantage—and 156 previously "
            "contaminated queries completely cleared of harmful passages. Third, at the individual factual-"
            "claim level, Unsupported-Claim Rate dropped by 51.24 percent, with the median falling all the way "
            "to zero—meaning more than half of SafeMedAI answers had zero unsupported statements. Hypothesis 3 "
            "is decisively supported."
        ),
        "emphasis": (
            "Emphasize the 20.6-to-1 query improvement ratio (351 vs. 17) and median UCR hitting 0.0000."
        ),
    },
    {
        "num": 11,
        "section": "Section 4: Experimental Results — Filter Detection & Context Purity",
        "presenter": "Presenter 3 — Gente, Daisyrie I.",
        "duration": "1.0 min",
        "layout": "fig_right",
        "figure": "fig14_context_composition_shift.png",
        "title": "SOP 3 Results: Context Composition Trajectory & Retention Trade-Off (H4)",
        "visual_points": [
            "3-Stage Document Trajectory (2,500 Top-5 Slots Each): Stage 1 Pool (25.9% HD) → Control Top-5 (48.5% HD; 1.87× amplification) → Treatment Top-5 (18.9% HD, 77.4% MD, 3.8% GD).",
            "H4 — Ground-Truth Retention (Hit@5): 23.60% (118/500) → 13.00% (65/500), −10.60 pts (b = 55 losses vs. c = 2 gains; McNemar χ² = 47.44, p = 5.68 × 10^-12) → SUPPORTED (Significant Retention Drop).",
            "Ground-Truth Retention Loss (GTRL): 0.6481 across the 152 queries holding ≥1 GD in Stage 1.",
            "Exact Causal Link: 100% of the 55 lost Hit@5 hits were directly blocked by single-threshold P(HD) > 0.32 gating.",
        ],
        "script": (
            "Figure 5 on screen tells the entire architectural story in one visual. Starting from 25.9 percent "
            "harmful candidates in initial retrieval, Standard RAG's relevance reranker amplified harmful "
            "content to nearly half of all generator slots—48.5 percent—whereas SafeMedAI cut harmful slots "
            "down to 18.9 percent. However, because we commit to objective scientific reporting, we also "
            "examined Ground-Truth Retention under Hypothesis 4. Hit@5 dropped significantly from 23.60 percent "
            "in Control to 13.00 percent in Treatment, with 55 queries losing their supportive abstract against "
            "only 2 gaining one, yielding a Ground-Truth Retention Loss of 64.81 percent among queries that had "
            "a ground-truth passage retrieved. Because Hypothesis 4 was pre-specified as two-sided, it is "
            "statistically supported—specifically documenting a real safety-versus-retention trade-off caused "
            "by thresholding harmful probability alone without checking ground-truth probability."
        ),
        "emphasis": (
            "This single chart wins over skeptical panelists: it visually proves BOTH why Standard RAG fails "
            "and why Stage 2's single-threshold rule caused GD retention loss."
        ),
    },

    # -------------------------------------------------------------------------
    # SECTION 5: RESULTS — ANSWER RELIABILITY & ACCURACY (Slides 12-14)
    # -------------------------------------------------------------------------
    {
        "num": 12,
        "section": "Section 5: Experimental Results — Answer Reliability & Accuracy",
        "presenter": "Presenter 3 — Gente, Daisyrie I.",
        "duration": "1.0 min",
        "layout": "fig_bottom",
        "figure": "fig11_paired_hallucination_matrices.png",
        "title": "SOP 2 Headline Results: Confirmatory H1 and H2a Decisively Supported",
        "visual_points": [
            "H1 (Single Confirmatory Endpoint — Hallucination Rate): 68.40% (342/500) → 47.80% (239/500) | −20.60 pts (−30.12% rel.) | 154 cured vs. 51 worsened | McNemar χ² = 50.75, p = 1.05 × 10^-12 | Wilcoxon p = 6.31 × 10^-13 → SUPPORTED.",
            "H2a (HD-Induced Hallucination Rate): 52.20% (261/500) → 20.60% (103/500) | −31.60 pts (−60.54% rel.) | 178 cured vs. 20 worsened (8.9:1 ratio) | McNemar χ² = 124.49, p = 6.58 × 10^-29 | Wilcoxon p = 2.96 × 10^-29 → SUPPORTED.",
            "Residual Nuance: Remaining 27.20 pts of non-HD hallucinations (47.80% − 20.60%) reflect generator-side inference errors over sparse text, motivating complementary generation-stage checks.",
        ],
        "script": (
            "Now we arrive at the central clinical test of our thesis under Statement of the Problem 2, "
            "evaluated across all 1,000 blinded GPT-4o judgments. Our single confirmatory endpoint, Hypothesis "
            "1, is decisively supported: Overall Hallucination Rate dropped by 20.60 percentage points—a 30.12 "
            "percent relative reduction—from 68.40 percent under Standard RAG to 47.80 percent under SafeMedAI, "
            "curing 154 hallucinated answers versus 51 moving the opposite way, with a McNemar p-value of 1.05 "
            "times 10 to the negative 12. Even stronger causal proof appears on the right in Hypothesis 2a: "
            "Harmful-Document-Induced Hallucinations plunged by 60.54 percent—from 52.20 percent down to 20.60 "
            "percent, curing 178 queries against just 20 regressions, nearly a nine-to-one victory. Notice how "
            "tightly that 60.5 percent drop mirrors our 61.1 percent drop in harmful context exposure—confirming "
            "the exact causal mechanism our thesis proposed, while transparently showing that 27.2 percentage "
            "points of non-retrieval hallucinations remain for generation-side safeguards."
        ),
        "emphasis": (
            "Pause cleanly after H1 (−30.12%, p = 1.05 × 10⁻¹²) and H2a (−60.54%, p = 6.58 × 10⁻²⁹). Point "
            "directly at cell b ('Eliminated by Filter': 154 and 178) vs. cell c (51 and 20)."
        ),
    },
    {
        "num": 13,
        "section": "Section 5: Experimental Results — Answer Reliability & Accuracy",
        "presenter": "Presenter 3 — Gente, Daisyrie I.",
        "duration": "1.0 min",
        "layout": "fig_right",
        "figure": "fig10_answer_outcomes_comparison.png",
        "title": "SOP 2 Deep Dive: Explaining Overall vs. Stratified Answer Accuracy (H2b)",
        "visual_points": [
            "H2b (Overall Raw Accuracy): 51.60% (258/500) → 33.20% (166/500), p = 9.81 × 10^-17 (opposite direction) → H2b Not Supported (Composite H2 Partially Supported).",
            "Why Raw Accuracy Dropped: 95.0% of PubMedQA test labels are Gold 'Yes' (475 vs. 25 'No'). When GD was absent, the strictly grounded binary generator refused to guess 'yes' and defaulted conservatively to 'no' (347 'no' vs. 241 in Control).",
            "Gold 'Yes' Stratum (n = 475): 51.79% → 30.95% (p = 3.00 × 10^-20).",
            "Gold 'No' Stratum (n = 25): 48.00% (12/25) → 76.00% (19/25) (+28.00 pts, 7 gains, 0 regressions, exact binomial p = 0.0156; Wilcoxon p = 0.0086) → SUPPORTED.",
            "Balanced Accuracy (50/50 Weighted): Improved from 49.89% (Control) to 53.47% (Treatment; +3.58 pts).",
        ],
        "script": (
            "On the second component of Hypothesis 2—binary Answer Accuracy—overall raw accuracy declined from "
            "51.60 percent under Control to 33.20 percent under Treatment, meaning Hypothesis 2b was not "
            "supported and composite Hypothesis 2 is partially supported. Rather than glossing over this "
            "result, the bar chart explains exactly why it occurred. First, 95 percent of our PubMedQA test "
            "questions carry a heuristic 'yes' label—475 'yes' versus only 25 'no'. Second, when SafeMedAI "
            "cleared harmful passages and left mostly neutral background abstracts, our strictly grounded "
            "binary prompt forbade guessing 'yes' without explicit support—so GPT-4o-mini shifted conservatively "
            "to 'Decision: no' in 347 queries compared with 241 in Control. Look at the remarkable consequence "
            "on the right two bar pairs: on true 'No' questions, SafeMedAI boosted accuracy by 28 full "
            "percentage points—from 48 percent to 76 percent with zero regressions, statistically significant "
            "at p equals 0.0156—and once class skew is removed, Balanced Accuracy actually rose from 49.89 "
            "percent to 53.47 percent."
        ),
        "emphasis": (
            "Never be defensive about H2b—frame it objectively as conservative grounding under a 95:5 class skew, "
            "backed by the +28-point Gold 'No' win and higher Balanced Accuracy."
        ),
    },
    {
        "num": 14,
        "section": "Section 5: Experimental Results — Answer Reliability & Accuracy",
        "presenter": "Presenter 3 — Gente, Daisyrie I.",
        "duration": "1.0 min",
        "layout": "fig_bottom",
        "figure": "fig12_paired_accuracy_hit5_matrices.png",
        "title": "Connecting the Dots: Paired Evidence Behind the Safety–Retention Trade-Off",
        "visual_points": [
            "Panel A (H2b Accuracy): 106 Control-only correct (b) vs. 14 Treatment-only correct (c); 152 both correct; 228 both incorrect.",
            "Panel B (H4 Hit@5 Retention): 55 Control-only GD hits (b) vs. 2 Treatment-only GD hits (c); 63 retained in both; 380 absent in both.",
            "Unified Mechanistic Diagnosis: Single-threshold gating on P(HD) > 0.32 ignored P(GD) → lost 55 GD hits → contexts filled with 77.4% neutral MD → strict binary prompt forced conservative 'no' decisions.",
            "Key Insight: The trade-off is NOT inherent to pre-reranking filtering—it is directly traceable to single-probability thresholding.",
        ],
        "script": (
            "Putting the paired contingency matrices for Answer Accuracy and Hit@5 side by side crystallizes "
            "one unified scientific insight. Both the 55 lost ground-truth hits on the right and the 106 "
            "affirmative accuracy losses on the left trace back to the exact same design choice: our Stage 2 "
            "classifier actually outputs three separate probabilities—Ground-Truth, Mediocre, and Harmful—yet "
            "our initial gating rule checked only whether harmful probability exceeded 0.32 without protecting "
            "documents that also scored highly as Ground-Truth. That diagnosis is extraordinarily valuable "
            "because it proves the safety-versus-retention trade-off is a localized, solvable thresholding "
            "artifact rather than a fundamental limit of pre-reranking filtering. To present our reliability "
            "audits, conclusions, and engineering roadmap, I now hand the floor to Christelle."
        ),
        "emphasis": (
            "Bridge smoothly from Results to Reliability & Conclusions: panels deeply respect teams who diagnose "
            "the exact root mechanism of a trade-off instead of merely reporting numbers."
        ),
    },

    # -------------------------------------------------------------------------
    # SECTION 6: RELIABILITY AUDITS & LIMITATIONS (Slide 15)
    # -------------------------------------------------------------------------
    {
        "num": 15,
        "section": "Section 6: Reliability Audits & Disclosed Limitations",
        "presenter": "Presenter 4 — Samson, Christelle Joy A.",
        "duration": "1.5 min",
        "layout": "two_col_audit",
        "title": "Measurement Reliability Audits and Transparent Study Limitations",
        "visual_points": [
            "Judge Self-Consistency (n = 50 blinded re-scores): 94.00% agreement, κ = 0.8804 (≥ 0.80 PASS), mean |ΔUCR| = 0.0244.",
            "Generator Stability (n = 20, temp = 0, seed = 42): 90.00% decision agreement, 80.00% flag agreement (κ = 0.5833); 10.00% exact wording match (cloud batching drift).",
            "Filter Multi-Seed & Test Concordance: 3-seed F1 SD = 0.0025; 100% inferential agreement across McNemar, permutation, and Wilcoxon (Pratt).",
            "Limitation 1 — Human Document-Label κ (n = 300): Automated labeler vs. Reviewer A κ = 0.2107, vs. Reviewer B κ = 0.2971 (criterion ≥ 0.80 not met; inter-human κ = 0.5919 at 87.0% raw agreement under prevalence paradox), though positive HD precision was 96.52% (111/115) and 98.26% (113/115).",
            "Limitation 2 — Human Claim Adjudication: Planned 200-answer human claim scoring was not collected within the study timetable and is disclosed openly rather than estimated.",
            "Limitation 3 — Scope: Single heuristic dataset (pqa_artificial) and single generator (GPT-4o-mini); non-clinical prototype.",
        ],
        "script": (
            "Thank you, Daisyrie. Before summarizing our conclusions, we want to share our quality-assurance "
            "audits and limitations with complete transparency. On internal measurement reliability, our "
            "blinded GPT-4o judge passed near-perfect repeatability on 50 re-scored answers with 94 percent "
            "agreement and a Cohen's kappa of 0.8804, while generator stability reached 90 percent decision "
            "agreement and every statistical test showed 100 percent concordance across McNemar, permutation, "
            "and Wilcoxon methods. On the limitation side, we disclose two critical boundaries openly. First, "
            "in our 300-pair blind human document-labeling audit, three-class kappa between our automated "
            "labeler and the two human reviewers was 0.2107 and 0.2971—below our 0.80 criterion—because human "
            "reviewers judged roughly 80 percent of dense-retrieved abstracts to be harmful (252 and 235 vs. "
            "115 by the model), creating strong prevalence compression even between the two humans (87 percent "
            "raw agreement yielding kappa 0.5919). Encouragingly, whenever our labeler called a document "
            "harmful, humans agreed 96.5 to 98.3 percent of the time. Second, external human claim adjudication "
            "of 200 generated answers could not be completed within our defense schedule and remains a priority "
            "verification step."
        ),
        "emphasis": (
            "Volunteering both the sub-0.80 document κ AND the uncollected 200-answer human adjudication proactively "
            "demonstrates high scientific integrity and preempts aggressive panel questioning."
        ),
    },

    # -------------------------------------------------------------------------
    # SECTION 7: SYNTHESIS, CONCLUSIONS & RECOMMENDATIONS (Slides 16-18)
    # -------------------------------------------------------------------------
    {
        "num": 16,
        "section": "Section 7: Synthesis, Conclusions & Recommendations",
        "presenter": "Presenter 4 — Samson, Christelle Joy A.",
        "duration": "0.75 min",
        "layout": "table_verdict",
        "title": "Master Hypothesis Verdict Scorecard (N = 500 Paired Queries)",
        "table_headers": ["Hypothesis / Endpoint", "Control → Treatment", "Relative / Shift", "Primary / Wilcoxon p", "Verdict (α = 0.05)"],
        "table_rows": [
            ["H1 (Confirmatory): Hallucination Rate", "0.6840 → 0.4780", "−30.12% rel.", "1.05e-12 / 6.31e-13", "SUPPORTED"],
            ["H2a: HD-Induced Hallucination Rate", "0.5220 → 0.2060", "−60.54% rel.", "6.58e-29 / 2.96e-29", "SUPPORTED"],
            ["H2b: Overall Answer Accuracy", "0.5160 → 0.3320", "Gold 'No': 48%→76%", "9.81e-17 / 4.53e-17", "Not supported (H2 Partial)"],
            ["H3: Final Context HD@Top-5", "0.4848 → 0.1888", "−61.06% rel.", "0.0001 / 4.08e-65", "SUPPORTED"],
            ["H4: Ground-Truth Retention (Hit@5)", "0.2360 → 0.1300", "GTRL = 0.6481", "5.68e-12 / 2.22e-12", "SUPPORTED (Retention drop)"],
            ["Supporting: Unsupported-Claim Rate", "0.2659 → 0.1297", "−51.24% rel.", "0.0001 / 1.08e-21", "SUPPORTED"],
            ["Supporting: Reranker-Pool HD Density", "0.3074 → 0.1291", "−58.00% rel.", "0.0001 / 1.92e-80", "SUPPORTED"],
        ],
        "visual_points": [
            "Decisively Supported: H1 (Primary Confirmatory), H2a, H3, H4 (retention shift), UCR, Reranker-Pool HD Density, and Gold 'No' Accuracy (p = 0.0156).",
            "Partially Supported: Composite H2 (H2a decisively supported; H2b raw accuracy declined under 95:5 skew while Balanced Accuracy rose 49.89% → 53.47%).",
            "100% Inferential Concordance across McNemar, 10,000-flip sign-flip permutation, and Paired Wilcoxon (Pratt).",
        ],
        "script": (
            "Slide 16 consolidates every pre-specified hypothesis test across our 500 paired queries. Our single "
            "confirmatory endpoint, H1, is decisively supported with a 30.12 percent reduction in hallucinations. "
            "H2a, H3, Unsupported-Claim Rate, and Reranker-Pool Harmful Density are all overwhelmingly "
            "supported with 51 to 61 percent relative reductions. Two-sided H4 is supported in the retention-"
            "drop direction, and composite H2 is partially supported—pairing a 60.5 percent drop in retrieval-"
            "induced hallucinations with a 28-point gain on negative clinical questions alongside conservative "
            "refusal on skewed 'yes' questions. Across all comparisons, McNemar, permutation, and Wilcoxon "
            "tests reached 100 percent agreement."
        ),
        "emphasis": (
            "Let this clean master scorecard sit visibly for 3–4 seconds so panelists can scan every verdict "
            "and p-value at a glance."
        ),
    },
    {
        "num": 17,
        "section": "Section 7: Synthesis, Conclusions & Recommendations",
        "presenter": "Presenter 4 — Samson, Christelle Joy A.",
        "duration": "0.85 min",
        "layout": "two_col_concl",
        "title": "Conclusions and Prioritized Recommendations",
        "visual_points": [
            "Conclusion 1 (Detection): Modular BiomedBERT Stage 2 screening isolates 72.73% of harmful abstracts (AUROC 0.8928) without altering legacy retrievers or rerankers.",
            "Conclusion 2 (Causal Mitigation): Decoupling safety from relevance breaks Standard RAG's 1.87× harm amplification, slashing HD@Top-5 (−61.1%), HDIHR (−60.5%), UCR (−51.2%), and Overall Hallucination (−30.1%).",
            "Conclusion 3 (Trade-Off): Single-threshold P(HD) > 0.32 gating creates a measured GD retention trade-off (GTRL 0.6481), shifting binary answers conservatively on 95%-yes skewed data while boosting Gold 'No' accuracy (76.0%) and Balanced Accuracy (53.47%).",
            "Conclusion 4 (Boundaries): Internal validity is strong (judge κ = 0.8804), while external clinical readiness requires human adjudication and calibrated labeling.",
            "Rec. 1 (Engineering): Upgrade to joint GD-protective multi-class gating (block only when P(HD) > τ AND P(GD) < τ_gd) with asymmetric GD loss weights.",
            "Rec. 2 (Prompting): Replace forced binary output with an explicit 'Insufficient Evidence' abstention state.",
            "Rec. 3 (Validation): Complete the 200-answer blinded human claim adjudication and expert codebook calibration toward κ ≥ 0.80.",
            "Rec. 4 (Generalization): Combine Stage 2 with post-generation claim verification and benchmark on balanced clinical datasets (pqa_labeled, BioASQ), domain retrievers (MedCPT), and latency profiling.",
        ],
        "script": (
            "From these results, we draw four conclusions: first, a modular pre-reranking cross-encoder filter "
            "accurately intercepts harmful biomedical abstracts without modifying existing rerankers; second, "
            "it breaks Standard RAG's 1.87-fold harm amplification and cuts hallucinations by nearly one-third "
            "overall and by three-fifths for retrieval-induced errors; third, gating on harmful probability "
            "alone creates a clear, diagnosable ground-truth retention trade-off; and fourth, strong internal "
            "validity must be paired with external human validation before clinical deployment. Accordingly, "
            "we offer four prioritized recommendations: first, upgrade single-threshold filtering to joint "
            "ground-truth-protective multi-class gating so supportive abstracts are shielded; second, restore "
            "an explicit 'Insufficient Evidence' abstention option in the generator; third, complete the "
            "200-answer blinded human claim adjudication and expert codebook calibration toward kappa 0.80; "
            "and fourth, pair pre-reranking screening with post-generation verification across balanced "
            "biomedical benchmarks and latency audits."
        ),
        "emphasis": (
            "Connect each recommendation 1-to-1 to a real finding from your own experiment—panels reward "
            "actionable, evidence-driven recommendations over generic wish lists."
        ),
    },
    {
        "num": 18,
        "section": "Section 7: Synthesis, Conclusions & Recommendations",
        "presenter": "Presenter 4 — Samson, Christelle Joy A.",
        "duration": "0.4 min",
        "layout": "closing",
        "title": "Thank You — Questions & Panel Discussion",
        "visual_points": [
            "SafeMedAI: Reducing Harmful Document Exposure in Biomedical RAG Using a Pre-Reranking Cross-Encoder Filter",
            "Group 7 — Biso, E. P. | Busilacan, A. M. T. | Gente, D. I. | Samson, C. J. A.",
            "Headline Evidence: H1 −30.12% (p = 1.05 × 10^-12) | H2a −60.54% (p = 6.58 × 10^-29) | H3 −61.06% (p = 0.0001) | UCR −51.24%",
            "Full Reproducibility Archive: 6 Raw Verification CSVs, Reproducibility Scripts, 300-DPI Figures & Statistician Submission Package Ready for Audit",
        ],
        "script": (
            "In summary, SafeMedAI demonstrates empirically that placing a dedicated cross-encoder safety "
            "filter ahead of relevance reranking cuts biomedical RAG hallucinations by 30 percent and harmful-"
            "document-induced hallucinations by over 60 percent, while illuminating the exact ground-truth-"
            "protective enhancements required for clinical readiness. Every dataset, statistical output, "
            "reproducibility script, and 300-DPI figure is archived cleanly in our Statistician Submission "
            "Package. Thank you very much for your time and attention—Group 7 is now ready to answer your "
            "questions."
        ),
        "emphasis": (
            "Keep this closing summary slide on screen during Q&A so the headline numbers remain immediately "
            "visible as panelists formulate their questions."
        ),
    },
]
