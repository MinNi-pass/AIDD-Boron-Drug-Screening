// @use-markdown
${{
  const SCHEMA_VERSION = "1.0";
  const STRUCTURED_BLOCK_START = "AIDD_STRUCTURED_JSON_START";
  const STRUCTURED_BLOCK_END = "AIDD_STRUCTURED_JSON_END";

  const LLM_CONFIG = {
    apiBase: "https://api.openai.com/v1",
    apiKey: "",
    model: "gpt-5-mini"
  };

  const safeField = (field) => {
    try {
      return (topItem.getField(field) || "").trim();
    } catch (e) {
      return "";
    }
  };

  const escapeHTML = (text) => String(text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  const normalizeText = (text) => String(text || "")
    .replace(/\r/g, "")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();

  const cleanModelJSON = (text) => {
    const raw = String(text || "").trim();
    if (!raw) {
      return "";
    }

    const fenceMatch = raw.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (fenceMatch && fenceMatch[1]) {
      return fenceMatch[1].trim();
    }

    const start = raw.indexOf("{");
    const end = raw.lastIndexOf("}");
    if (start >= 0 && end > start) {
      return raw.slice(start, end + 1).trim();
    }
    return raw;
  };

  const safeJSON = (value, fallback) => {
    try {
      return JSON.parse(value);
    } catch (e) {
      return fallback;
    }
  };

  const getAuthors = () => {
    try {
      return (topItem.getCreators() || [])
        .map((creator) => [creator.firstName, creator.lastName].filter(Boolean).join(" ").trim())
        .filter(Boolean);
    } catch (e) {
      return [];
    }
  };

  const getTags = () => {
    try {
      return (topItem.getTags() || []).map((tag) => tag.tag).filter(Boolean);
    } catch (e) {
      return [];
    }
  };

  const getAttachmentText = async () => {
    try {
      const attachments = Zotero.Items.get(topItem.getAttachments()) || [];
      const pdfs = attachments.filter((item) => item.isPDFAttachment && item.isPDFAttachment());
      if (!pdfs.length) {
        return "";
      }
      const text = await pdfs[0].attachmentText;
      return normalizeText(text);
    } catch (e) {
      return "";
    }
  };

  const summarizeCompoundLine = (compound) => {
    const parts = [];
    if (compound.compound_name) parts.push(compound.compound_name);
    if (compound.delivery_modality && compound.delivery_modality !== "unknown") parts.push(`delivery=${compound.delivery_modality}`);
    if (compound.target_name && compound.target_name !== "unknown") parts.push(`target=${compound.target_name}`);
    if (compound.tn_ratio && compound.tn_ratio !== "unknown") parts.push(`T/N=${compound.tn_ratio}`);
    if (compound.priority && compound.priority !== "unknown") parts.push(`priority=${compound.priority}`);
    return parts.join(" | ") || "No compound-level details extracted.";
  };

  const buildFallbackPayload = (paper, reason) => ({
    schema_version: SCHEMA_VERSION,
    extraction_status: "llm_failed",
    paper,
    compounds: [],
    failure_reason: reason
  });

  const paper = {
    title: safeField("title"),
    year: (safeField("date").match(/(19|20)\d{2}/) || [""])[0],
    journal: safeField("publicationTitle"),
    doi: safeField("DOI"),
    url: safeField("url"),
    authors: getAuthors(),
    zotero_item_key: topItem.key || "",
    tags: getTags(),
    retrieval_date: new Date().toISOString().slice(0, 10)
  };

  const abstractNote = normalizeText(safeField("abstractNote"));
  const fullText = await getAttachmentText();
  const sourceText = fullText || abstractNote;

  let payload = buildFallbackPayload(paper, "LLM was not called.");

  if (!LLM_CONFIG.apiKey) {
    payload = buildFallbackPayload(paper, "LLM API key is not configured.");
  } else if (!sourceText) {
    payload = buildFallbackPayload(paper, "No abstract or PDF text was available.");
  } else {
    const prompt = `
You are extracting BNCT and boron-drug literature facts for a scientific data pipeline.

Rules:
- Return JSON only. No markdown. No explanations. No chain-of-thought.
- Use null for unknown scalar values and [] for unknown list values.
- Do not invent SMILES, yields, targets, or synthesis conditions.
- Split multiple compounds into compounds[].
- Keep only explicit facts from the text.
- extraction_status must be "ai_extracted_review_needed" if extraction succeeds.

Return exactly this JSON schema:
{
  "schema_version": "${SCHEMA_VERSION}",
  "extraction_status": "ai_extracted_review_needed",
  "paper": {
    "title": string | null,
    "year": string | null,
    "journal": string | null,
    "doi": string | null,
    "url": string | null,
    "authors": string[],
    "zotero_item_key": string | null,
    "tags": string[],
    "retrieval_date": string | null
  },
  "compounds": [
    {
      "compound_name": string | null,
      "compound_aliases": string[],
      "compound_role": string | null,
      "smiles_raw": string | null,
      "inchi": string | null,
      "inchikey": string | null,
      "formula": string | null,
      "molecular_weight_reported": number | null,
      "charge_reported": number | null,
      "boron_chemotype": string | null,
      "boron_count_reported": number | null,
      "boron_fraction_wt_reported": number | null,
      "delivery_modality": string | null,
      "target_name": string | null,
      "species": string | null,
      "cell_line": string | null,
      "tumor_model": string | null,
      "subcellular_targeting": string | null,
      "tn_ratio": string | null,
      "boron_uptake_value": number | null,
      "boron_uptake_unit": string | null,
      "efficacy_summary": string | null,
      "toxicity_summary": string | null,
      "dataset_candidate": string | null,
      "docking_candidate": string | null,
      "priority": string | null,
      "evidence_note": string | null,
      "synthesis_records": [
        {
          "step_index": number | null,
          "product_name": string | null,
          "product_smiles": string | null,
          "starting_materials": string[],
          "reagents": string[],
          "catalysts": string[],
          "solvents": string[],
          "temperature": string | null,
          "time": string | null,
          "yield_percent": number | null,
          "purification": string | null,
          "evidence_note": string | null
        }
      ]
    }
  ]
}

Known paper metadata:
${JSON.stringify(paper, null, 2)}

Literature text:
${sourceText.slice(0, 20000)}
`;

    try {
      const response = await Zotero.HTTP.request("POST", `${LLM_CONFIG.apiBase.replace(/\/$/, "")}/chat/completions`, {
        body: JSON.stringify({
          model: LLM_CONFIG.model,
          messages: [{ role: "user", content: prompt }],
          temperature: 0.1
        }),
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${LLM_CONFIG.apiKey}`
        },
        timeout: 300000
      });

      const parsed = safeJSON(response.responseText, {});
      const content = parsed?.choices?.[0]?.message?.content || "";
      const payloadText = cleanModelJSON(content);
      const modelPayload = safeJSON(payloadText, null);

      if (modelPayload && typeof modelPayload === "object") {
        payload = {
          schema_version: modelPayload.schema_version || SCHEMA_VERSION,
          extraction_status: modelPayload.extraction_status || "ai_extracted_review_needed",
          paper: { ...paper, ...(modelPayload.paper || {}) },
          compounds: Array.isArray(modelPayload.compounds) ? modelPayload.compounds : []
        };
      } else {
        payload = buildFallbackPayload(paper, "LLM response was not valid JSON.");
      }
    } catch (e) {
      payload = buildFallbackPayload(paper, `LLM request failed: ${e.message}`);
    }
  }

  const compoundListHTML = (payload.compounds || []).length
    ? `<ul>${payload.compounds.map((compound) => `<li>${escapeHTML(summarizeCompoundLine(compound))}</li>`).join("")}</ul>`
    : "<p>No compound rows were extracted. Review the source text and API configuration.</p>";

  const synthesisCount = (payload.compounds || []).reduce((total, compound) => {
    const records = Array.isArray(compound.synthesis_records) ? compound.synthesis_records.length : 0;
    return total + records;
  }, 0);

  const structuredJSON = escapeHTML(JSON.stringify(payload, null, 2));

  return `
<h1>BNCT Literature Extraction Note</h1>
<p><b>Title:</b> ${escapeHTML(paper.title || "Untitled")}</p>
<p><b>Journal:</b> ${escapeHTML(paper.journal || "Unknown")} | <b>Year:</b> ${escapeHTML(paper.year || "Unknown")}</p>
<p><b>DOI:</b> ${escapeHTML(paper.doi || "N/A")}</p>
<p><b>Authors:</b> ${escapeHTML((paper.authors || []).join("; ") || "Unknown")}</p>
<p><b>Extraction status:</b> ${escapeHTML(payload.extraction_status || "unknown")}</p>

<h2>Literature Overview</h2>
<p>${escapeHTML(abstractNote || "No abstract available.")}</p>

<h2>BNCT Relevance Snapshot</h2>
<p>Compound rows extracted: ${escapeHTML(String((payload.compounds || []).length))}</p>
<p>Synthesis records extracted: ${escapeHTML(String(synthesisCount))}</p>
${compoundListHTML}

<h2>AIDD Value</h2>
<p>This note stores a machine-readable JSON block for downstream BNCT ranking, boron-aware curation, and later training-table generation.</p>

<h2>Machine Block</h2>
<pre>${STRUCTURED_BLOCK_START}
${structuredJSON}
${STRUCTURED_BLOCK_END}</pre>
`;
}}$
