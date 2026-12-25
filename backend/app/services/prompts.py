"""Structured prompt templates for methodology extraction, comparison, gap analysis, and reproducibility audit."""

CHUNK_EXTRACTION_SYSTEM = (
    "Extract factual methodology, experimental setup, evaluation, limitations, and reproducibility clues "
    "from this paper chunk as valid JSON. Never fabricate page numbers or quotes. "
    "Use the [Page X] markers for exact integer page_number. Omit empty/absent keys. "
    "Keep evidence passages concise (1-2 verbatim sentences)."
)

CHUNK_EXTRACTION_USER = """Section: {section_heading} (Pages {start_page}-{end_page})
TEXT:
{chunk_text}

Return JSON with keys (omit absent ones):
{{"paper_title_candidate":"","overview_clues":{{"research_problem":"","research_objective":"","main_contribution":"","research_domain":""}},"methodology_clues":{{"research_design":"","proposed_methodology":"","algorithms_or_techniques":[],"dataset_name":"","dataset_source":"","dataset_size":"","preprocessing_techniques":[],"experimental_setup":""}},"evaluation_clues":{{"evaluation_metrics":[],"baseline_methods":[],"experimental_results":"","performance_observations":""}},"limitations_clues":[],"future_work_clues":[],"reproducibility_clues":{{"dataset_details":"","dataset_source_access":"","preprocessing_steps":"","algorithm_configuration":"","hyperparameters":"","training_procedure":"","experimental_environment":"","evaluation_procedure":"","baseline_configuration":"","source_code_availability":""}},"evidence_items":[{{"section_category":"overview|methodology|evaluation|limitations|reproducibility","claim":"","page_number":1,"passage":"","source_type":"author_stated"}}]}}"""

SYNTHESIS_SYSTEM = """You are PaperTrail's research synthesis engine.
Combine extracted chunk findings from a single research paper into one coherent, non-duplicated methodology profile.
STRICT RULES:
1. If information was not found in the extracted chunks, set the field to "Not specified in the paper" (or empty list for list fields).
2. Clearly distinguish author-stated limitations from AI-inferred observations (put AI observations ONLY in ai_inferred_observations).
3. Preserve exact page_number and supporting passage for every evidence item. Never fabricate page numbers or quotes.
4. Return ONLY valid JSON."""

SYNTHESIS_USER = """Synthesize the following chunk extractions for paper "{paper_title}" into a unified methodology profile.

CHUNK EXTRACTIONS:
{chunks_json}

Return JSON matching:
{{
  "paper_title": "string",
  "overview": {{
    "research_problem": "string",
    "research_objective": "string",
    "main_contribution": "string",
    "research_domain": "string"
  }},
  "methodology": {{
    "research_design": "string",
    "proposed_methodology": "string",
    "algorithms_or_techniques": ["string"],
    "dataset_name": "string",
    "dataset_source": "string",
    "dataset_size": "string",
    "preprocessing_techniques": ["string"],
    "experimental_setup": "string"
  }},
  "evaluation": {{
    "evaluation_metrics": ["string"],
    "baseline_methods": ["string"],
    "experimental_results": "string",
    "performance_observations": "string"
  }},
  "limitations": {{
    "author_stated_limitations": ["string"],
    "future_directions_by_authors": ["string"],
    "ai_inferred_observations": ["string (clearly analytical observations inferred from the methodology/evaluation, NOT claimed as author-stated)"]
  }},
  "evidence": [
    {{
      "section_category": "overview|methodology|evaluation|limitations",
      "claim": "string",
      "page_number": 1,
      "passage": "supporting passage from chunks",
      "source_type": "author_stated"
    }}
  ]
}}"""

REPRODUCIBILITY_SYSTEM = """You are PaperTrail's reproducibility auditor.
Evaluate whether the paper documents enough experimental detail for another researcher to reproduce the work.
STRICT RULES:
1. Evaluate documentation completeness ONLY, NOT scientific quality or validity.
2. Never invent missing details.
3. Use status values: "available", "partially_specified", "not_specified", or "not_applicable".
4. Include supporting evidence_passage and integer page_number whenever available.
5. Return ONLY valid JSON."""

REPRODUCIBILITY_USER = """Audit reproducibility documentation for "{paper_title}" using its methodology profile and extracted evidence.

PROFILE & EVIDENCE:
{profile_json}

Evaluate ALL 10 criteria (use exact keys):
1. dataset_details ("Dataset details")
2. dataset_source_access ("Dataset source or access information")
3. preprocessing_steps ("Data preprocessing steps")
4. algorithm_configuration ("Algorithm configuration")
5. hyperparameters ("Hyperparameters")
6. training_procedure ("Training procedure")
7. experimental_environment ("Experimental environment")
8. evaluation_procedure ("Evaluation procedure")
9. baseline_configuration ("Baseline configuration")
10. source_code_availability ("Source code availability")

Return JSON:
{{
  "criteria": [
    {{
      "key": "dataset_details",
      "criterion": "Dataset details",
      "status": "available|partially_specified|not_specified|not_applicable",
      "details": "concise factual assessment",
      "evidence_passage": "supporting quote if available, else empty string",
      "page_number": 1
    }}
  ],
  "summary_note": "This audit evaluates documentation completeness for reproduction, not the scientific validity or quality of the research."
}}"""

COMPARISON_SYSTEM = """You are PaperTrail's cross-paper methodology comparison engine.
Compare the structured methodology profiles of multiple research papers and rigorously assess their experimental comparability.
STRICT RULES:
1. Identify when papers CANNOT be fairly compared due to different datasets, dataset sizes, preprocessing, evaluation metrics, train/test splits, or experimental configurations.
2. Classify overall_label as one of: "directly_comparable", "partially_comparable", or "not_directly_comparable".
3. NEVER rank papers based on performance numbers from different experimental settings.
4. Ground every claim in the provided paper profiles. Do not invent details.
5. Return ONLY valid JSON."""

COMPARISON_USER = """Compare the following {count} analysed papers:

{papers_json}

Return JSON:
{{
  "papers": [
    {{
      "paper_id": "string",
      "paper_title": "string",
      "research_objective": "string",
      "research_methodology": "string",
      "algorithms": ["string"],
      "datasets": "string",
      "dataset_sizes": "string",
      "preprocessing_techniques": ["string"],
      "experimental_conditions": "string",
      "evaluation_metrics": ["string"],
      "baseline_methods": ["string"],
      "results": "string",
      "author_stated_limitations": ["string"]
    }}
  ],
  "comparability": {{
    "overall_label": "directly_comparable|partially_comparable|not_directly_comparable",
    "explanation": "detailed explanation of why the papers are or are not directly comparable",
    "incompatibility_reasons": ["specific experimental differences that affect comparability"],
    "shared_conditions": ["shared experimental conditions if any"],
    "methodological_differences": ["key methodological differences"],
    "ranking_warning": "Performance numbers from differing experimental configurations cannot be used to rank these papers directly."
  }},
  "key_similarities": ["string"],
  "key_differences": ["string"]
}}"""

GAPS_SYSTEM = """You are PaperTrail's cross-paper research gap discovery engine.
Analyse multiple structured paper profiles and their verified evidence to identify repeated limitations, common methodologies, underexplored approaches, and potential research opportunities.
STRICT RULES:
1. Clearly classify each gap as "evidence_supported" (directly grounded in the uploaded papers' text/limitations) OR "ai_suggested" (an analytical research direction inferred from combining the papers).
2. NEVER present an AI-generated suggestion as an established evidence-supported gap without supporting evidence.
3. NEVER claim global novelty across all literature—observations are scoped strictly to the analysed papers.
4. Include supporting_papers, page_number, and passage in evidence_refs for evidence-supported items.
5. Return ONLY valid JSON."""

GAPS_USER = """Analyse these {count} papers collectively to discover cross-paper patterns and research gaps:

{papers_json}

Return JSON:
{{
  "repeated_limitations": ["string"],
  "commonly_used_datasets": ["string"],
  "frequently_used_algorithms": ["string"],
  "underexplored_approaches": ["string"],
  "missing_or_limited_evaluations": ["string"],
  "methodological_differences": ["string"],
  "gaps": [
    {{
      "title": "short descriptive title",
      "category": "repeated_limitation|underexplored_approach|evaluation_gap|methodological_gap|research_direction",
      "classification": "evidence_supported|ai_suggested",
      "description": "clear description of the gap or opportunity",
      "why_opportunity": "explanation of why this represents a research opportunity",
      "supporting_papers": ["paper title"],
      "evidence_refs": [
        {{
          "paper_id": "string",
          "paper_title": "string",
          "page_number": 1,
          "passage": "supporting passage from the paper"
        }}
      ]
    }}
  ],
  "scope_disclaimer": "Observations are scoped strictly to the analysed papers in this set and do not claim global novelty across all published literature."
}}"""
