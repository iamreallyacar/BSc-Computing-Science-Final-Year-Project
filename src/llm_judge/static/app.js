(() => {
  const state = {
    runs: [],
    warnings: [],
    resultsDir: "",
    exists: true,
    sortKey: "forward_accuracy",
    sortDir: "desc",
    selectedRunId: null,
    selectedRunDetail: null,
    pairFilter: "all",
    pairCategory: "",
    pairPref: "",
    pairSearch: "",
    pairPage: 1,
    pairPageSize: 25,
    pairsRequestSeq: 0,
    searchTimer: null,
    diffPage: 1,
    diffPageSize: 50,
    currentPairs: [],
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function pct(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return `${(Number(val) * 100).toFixed(1)}%`;
  }

  function num(val, digits = 3) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toFixed(digits);
  }

  function positionBiasDelta(run) {
    const pb = run.position_bias || {};
    const total = run.num_samples || 0;
    if (!total) return 0;
    return ((pb.always_first_slot || 0) - (pb.always_second_slot || 0)) / total;
  }

  function runMetricValue(run, key) {
    switch (key) {
      case "model_name":
        return run.model_name || "";
      case "benchmark":
        return run.benchmark || "";
      case "num_samples":
        return run.num_samples || 0;
      case "forward_accuracy":
        return run.agreement?.forward_accuracy ?? -1;
      case "consistent_only_accuracy":
        return run.agreement?.consistent_only_accuracy ?? -1;
      case "forward_cohens_kappa":
        return run.agreement?.forward_cohens_kappa ?? -1;
      case "consistency_rate":
        return run.position_bias?.consistency_rate ?? -1;
      case "position_bias":
        return positionBiasDelta(run);
      case "length_bias_delta":
        return run.length_bias?.length_bias_delta ?? 0;
      case "parse_failure_rate":
        return run.parse_failures?.rate ?? 0;
      default:
        return 0;
    }
  }

  function showError(message) {
    const banner = $("error-banner");
    if (!banner) return;
    banner.textContent = `Error: ${message}`;
    banner.classList.remove("hidden");
  }

  function clearError() {
    const banner = $("error-banner");
    if (!banner) return;
    banner.textContent = "";
    banner.classList.add("hidden");
  }

  async function fetchJson(url) {
    const res = await fetch(url);
    const text = await res.text();
    let data = null;
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = null;
      }
    }
    if (!res.ok) {
      throw new Error((data && data.error) || `HTTP ${res.status}`);
    }
    if (data === null) {
      throw new Error("Server returned an empty or non-JSON response.");
    }
    clearError();
    return data;
  }

  function switchTab(tabName) {
    document.querySelectorAll(".tab").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("hidden", panel.id !== `tab-${tabName}`);
    });
  }

  function renderWarnings() {
    const banner = $("warnings-banner");
    if (!state.warnings.length) {
      banner.classList.add("hidden");
      banner.innerHTML = "";
      return;
    }
    banner.classList.remove("hidden");
    const items = state.warnings
      .map((w) => `<li><strong>${escapeHtml(w.run_id)}</strong>: ${escapeHtml(w.reason)}</li>`)
      .join("");
    banner.innerHTML = `<strong>Skipped ${state.warnings.length} incomplete or corrupted run director${state.warnings.length === 1 ? "y" : "ies"}:</strong><ul>${items}</ul>`;
  }

  function populateFilterDropdowns() {
    const benchmarks = [...new Set(state.runs.map((r) => r.benchmark))].sort();
    const models = [...new Set(state.runs.map((r) => r.model_name))].sort();

    const benchSel = $("filter-benchmark");
    const prevBench = benchSel.value;
    benchSel.innerHTML = `<option value="">All benchmarks</option>` + benchmarks.map((b) => `<option value="${escapeHtml(b)}">${escapeHtml(b)}</option>`).join("");
    benchSel.value = benchmarks.includes(prevBench) ? prevBench : "";

    const modelSel = $("filter-model");
    const prevModel = modelSel.value;
    modelSel.innerHTML = `<option value="">All models</option>` + models.map((m) => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join("");
    modelSel.value = models.includes(prevModel) ? prevModel : "";

    const runOptions = state.runs
      .map((r) => `<option value="${escapeHtml(r.run_id)}">${escapeHtml(r.run_id)} (${escapeHtml(r.benchmark)})</option>`)
      .join("");

    $("inspector-run-select").innerHTML = runOptions;
    $("diff-run-a").innerHTML = runOptions;
    $("diff-run-b").innerHTML = runOptions;

    if (state.runs.length) {
      if (!state.selectedRunId || !state.runs.some((r) => r.run_id === state.selectedRunId)) {
        state.selectedRunId = state.runs[0].run_id;
      }
      $("inspector-run-select").value = state.selectedRunId;
      $("diff-run-a").value = state.runs[0].run_id;
      $("diff-run-b").value = state.runs.length > 1 ? state.runs[1].run_id : state.runs[0].run_id;
    }
  }

  function filteredSortedRuns() {
    const bench = $("filter-benchmark").value;
    const model = $("filter-model").value;
    const filtered = state.runs.filter((r) => (!bench || r.benchmark === bench) && (!model || r.model_name === model));
    const dir = state.sortDir === "asc" ? 1 : -1;
    filtered.sort((a, b) => {
      const va = runMetricValue(a, state.sortKey);
      const vb = runMetricValue(b, state.sortKey);
      if (typeof va === "string" || typeof vb === "string") {
        return String(va).localeCompare(String(vb)) * dir;
      }
      return (va - vb) * dir;
    });
    return filtered;
  }

  function renderRunsTable() {
    const rows = filteredSortedRuns();
    const tbody = $("runs-tbody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;color:var(--muted)">No runs match the current filters.</td></tr>`;
      renderCharts([]);
      return;
    }

    tbody.innerHTML = rows
      .map((r) => {
        const pb = positionBiasDelta(r);
        return `
          <tr>
            <td><strong>${escapeHtml(r.model_name)}</strong></td>
            <td><span class="badge badge-info">${escapeHtml(r.benchmark)}</span></td>
            <td class="num">${escapeHtml(r.num_samples)}</td>
            <td class="num">${pct(r.agreement?.forward_accuracy)}</td>
            <td class="num">${pct(r.agreement?.consistent_only_accuracy)}</td>
            <td class="num">${num(r.agreement?.forward_cohens_kappa, 3)}</td>
            <td class="num">${pct(r.position_bias?.consistency_rate)}</td>
            <td class="num">${(pb >= 0 ? "+" : "") + (pb * 100).toFixed(1)}%</td>
            <td class="num">${((r.length_bias?.length_bias_delta ?? 0) >= 0 ? "+" : "") + ((r.length_bias?.length_bias_delta ?? 0) * 100).toFixed(1)}%</td>
            <td class="num">${pct(r.parse_failures?.rate)}</td>
            <td><button class="btn btn-secondary inspect-run-btn" data-run-id="${escapeHtml(r.run_id)}" type="button">Inspect</button></td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll(".inspect-run-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedRunId = btn.dataset.runId;
        $("inspector-run-select").value = state.selectedRunId;
        switchTab("inspector");
        loadSelectedRun();
      });
    });

    renderCharts(rows);
  }

  function renderBarChart(containerId, rows, series) {
    const container = $(containerId);
    if (!rows.length) {
      container.innerHTML = `<p style="color:var(--muted);font-size:0.85rem">No data to chart.</p>`;
      return;
    }
    const barHeight = 16;
    const groupGap = 16;
    const rowHeight = series.length * (barHeight + 4) + groupGap;
    const labelWidth = 175;
    const chartWidth = 340;
    const totalWidth = labelWidth + chartWidth + 60;
    const totalHeight = rows.length * rowHeight + 36;

    const legend = series
      .map(
        (s, i) =>
          `<rect x="${labelWidth + i * 165}" y="4" width="12" height="12" rx="2" fill="${s.color}"></rect>` +
          `<text x="${labelWidth + i * 165 + 18}" y="14" fill="#cbd5e1" font-size="11">${escapeHtml(s.label)}</text>`
      )
      .join("");

    const bars = rows
      .map((r, idx) => {
        const y0 = 28 + idx * rowHeight;
        const label = r.run_id.length > 22 ? r.run_id.slice(0, 21) + "…" : r.run_id;
        let out = `<text x="${labelWidth - 8}" y="${y0 + barHeight}" fill="#e2e8f0" font-size="11" text-anchor="end">${escapeHtml(label)}</text>`;
        series.forEach((s, si) => {
          const val = s.getValue(r);
          const barVal = s.getBarValue ? s.getBarValue(val) : Math.max(0, Math.min(1, Math.abs(val)));
          const clamped = Math.max(0, Math.min(1, barVal));
          const w = Math.max(2, clamped * chartWidth);
          const y = y0 + si * (barHeight + 4);
          out += `<rect x="${labelWidth}" y="${y}" width="${w.toFixed(1)}" height="${barHeight}" rx="3" fill="${s.color}"></rect>`;
          out += `<text x="${labelWidth + w + 6}" y="${y + 12}" fill="#94a3b8" font-size="11">${escapeHtml(s.format(val))}</text>`;
        });
        return out;
      })
      .join("");

    container.innerHTML = `<svg width="${totalWidth}" height="${totalHeight}" viewBox="0 0 ${totalWidth} ${totalHeight}" role="img">${legend}${bars}</svg>`;
  }

  function renderCharts(rows) {
    renderBarChart("chart-agreement", rows, [
      {
        label: "Human Agreement",
        color: "#38bdf8",
        getValue: (r) => r.agreement?.forward_accuracy ?? 0,
        format: (v) => pct(v),
      },
      {
        label: "Cohen's κ",
        color: "#a78bfa",
        getValue: (r) => r.agreement?.forward_cohens_kappa ?? 0,
        getBarValue: (v) => Math.max(0, v),
        format: (v) => num(v, 3),
      },
    ]);

    renderBarChart("chart-bias", rows, [
      {
        label: "Pos. Consistency",
        color: "#22c55e",
        getValue: (r) => r.position_bias?.consistency_rate ?? 0,
        format: (v) => pct(v),
      },
      {
        label: "|Length Bias Δ|",
        color: "#f59e0b",
        getValue: (r) => Math.abs(r.length_bias?.length_bias_delta ?? 0),
        format: (v) => pct(v),
      },
    ]);
  }

  function renderRunDetail(detail) {
    const kpis = [
      ["Benchmark", detail.benchmark],
      ["Policy", detail.prompt_policy],
      ["Pairs", detail.num_samples],
      ["Human Agreement", pct(detail.agreement?.forward_accuracy)],
      ["Consistent Agreement", pct(detail.agreement?.consistent_only_accuracy)],
      ["Cohen's κ", num(detail.agreement?.forward_cohens_kappa, 3)],
      ["Pos. Consistency", pct(detail.position_bias?.consistency_rate)],
      ["Parse Failures", `${detail.parse_failures?.count ?? 0} (${pct(detail.parse_failures?.rate)})`],
    ];
    $("run-kpi-grid").innerHTML = kpis
      .map(([k, v]) => `<div class="kpi"><div class="kpi-label">${escapeHtml(k)}</div><div class="kpi-value">${escapeHtml(v)}</div></div>`)
      .join("");

    const breakdownEl = $("benchmark-breakdown");
    const bm = detail.benchmark_metrics;
    if (!bm) {
      breakdownEl.classList.add("hidden");
      breakdownEl.innerHTML = "";
    } else {
      breakdownEl.classList.remove("hidden");
      if (bm.type === "rewardbench-v1") {
        const rows = Object.entries(bm.per_category || {})
          .map(
            ([cat, s]) =>
              `<tr><td>${escapeHtml(cat)}</td><td class="num">${escapeHtml(s.count)}</td><td class="num">${pct(s.forward_accuracy)}</td><td class="num">${pct(s.swapped_accuracy)}</td><td class="num">${pct(s.consistency_rate)}</td></tr>`
          )
          .join("");
        breakdownEl.innerHTML = `
          <h3>RewardBench v1 Category Breakdown (Category-Averaged Score: ${pct(bm.category_averaged_score)})</h3>
          <div class="table-wrap"><table><thead><tr><th>Category</th><th class="num">Pairs</th><th class="num">Forward Acc</th><th class="num">Swapped Acc</th><th class="num">Consistency</th></tr></thead><tbody>${rows}</tbody></table></div>
        `;
      } else if (bm.type === "rewardbench-v2") {
        const rows = Object.entries(bm.per_category || {})
          .map(
            ([cat, s]) =>
              `<tr><td>${escapeHtml(cat)}</td><td class="num">${escapeHtml(s.count)}</td><td class="num">${escapeHtml(s.num_prompts)}</td><td class="num">${pct(s.pairwise_accuracy)}</td><td class="num">${pct(s.prompt_accuracy)}</td></tr>`
          )
          .join("");
        breakdownEl.innerHTML = `
          <h3>RewardBench v2 Breakdown (Prompt-Level Acc: ${pct(bm.overall_prompt_accuracy)} &middot; Category-Avg: ${pct(bm.category_averaged_score)})</h3>
          <div class="table-wrap"><table><thead><tr><th>Category</th><th class="num">Pairs</th><th class="num">Prompts</th><th class="num">Pairwise Acc</th><th class="num">Prompt-Level Acc</th></tr></thead><tbody>${rows}</tbody></table></div>
        `;
      } else if (bm.type === "helpsteer2") {
        const rows = Object.entries(bm.by_preference_strength || {})
          .map(
            ([bucket, s]) =>
              `<tr><td>${escapeHtml(bucket)}</td><td class="num">${escapeHtml(s.count)}</td><td class="num">${pct(s.forward_accuracy)}</td><td class="num">${pct(s.swapped_accuracy)}</td><td class="num">${pct(s.consistency_rate)}</td></tr>`
          )
          .join("");
        breakdownEl.innerHTML = `
          <h3>HelpSteer2 Breakdown by Preference Strength</h3>
          <div class="table-wrap"><table><thead><tr><th>Strength</th><th class="num">Pairs</th><th class="num">Forward Acc</th><th class="num">Swapped Acc</th><th class="num">Consistency</th></tr></thead><tbody>${rows}</tbody></table></div>
        `;
      }
    }

    const catSel = $("pair-category-select");
    const cats = detail.available_categories || [];
    catSel.classList.toggle("hidden", !cats.length);
    catSel.innerHTML = `<option value="">All categories</option>` + cats.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
    catSel.value = "";
    state.pairCategory = "";

    const prefSel = $("pair-pref-select");
    const prefs = detail.available_preference_strengths || [];
    prefSel.classList.toggle("hidden", !prefs.length);
    prefSel.innerHTML = `<option value="">All pref. strengths</option>` + prefs.map((p) => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join("");
    prefSel.value = "";
    state.pairPref = "";
  }

  async function loadPairs() {
    if (!state.selectedRunId) return;
    const seq = ++state.pairsRequestSeq;
    const params = new URLSearchParams({
      filter: state.pairFilter,
      page: String(state.pairPage),
      page_size: String(state.pairPageSize),
    });
    if (state.pairCategory) params.set("category", state.pairCategory);
    if (state.pairPref) params.set("preference_strength", state.pairPref);
    if (state.pairSearch) params.set("search", state.pairSearch);

    const data = await fetchJson(`/api/runs/${encodeURIComponent(state.selectedRunId)}/pairs?${params.toString()}`);
    if (seq !== state.pairsRequestSeq) return;
    state.pairPage = data.page;
    state.currentPairs = data.items || [];

    const tbody = $("pairs-tbody");
    if (!state.currentPairs.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--muted)">No pairs match the current filter.</td></tr>`;
    } else {
      tbody.innerHTML = state.currentPairs
        .map((p, idx) => {
          const flags = [];
          if (p.has_parse_failure) flags.push(`<span class="badge badge-bad">parse fail</span>`);
          if (p.is_position_flip) flags.push(`<span class="badge badge-warn">pos flip</span>`);
          if (p.is_human_disagreement) flags.push(`<span class="badge badge-purple">disagree</span>`);
          if (!flags.length) flags.push(`<span class="badge badge-ok">agree</span>`);
          const meta = [p.category, p.preference_strength_bucket ? `pref ${p.preference_strength_bucket}` : ""].filter(Boolean).join(" · ") || "—";
          return `
            <tr class="clickable" data-pair-idx="${idx}">
              <td><code>${escapeHtml(p.sample_id)}</code></td>
              <td>${escapeHtml(meta)}</td>
              <td><strong>${escapeHtml(p.human_winner)}</strong></td>
              <td>${escapeHtml(p.forward.canonical_winner)} <span style="color:var(--muted)">(raw: ${escapeHtml(p.forward.raw_winner)})</span></td>
              <td>${escapeHtml(p.swapped.canonical_winner)} <span style="color:var(--muted)">(raw: ${escapeHtml(p.swapped.raw_winner)})</span></td>
              <td>${flags.join("")}</td>
            </tr>
          `;
        })
        .join("");

      tbody.querySelectorAll("tr.clickable").forEach((tr) => {
        tr.addEventListener("click", () => {
          const pair = state.currentPairs[Number(tr.dataset.pairIdx)];
          if (pair) renderPairDetail(pair);
        });
      });
    }

    $("pairs-pagination-info").textContent = `Showing ${state.currentPairs.length} of ${data.total} pairs (page ${data.page} of ${data.total_pages})`;
    $("pairs-prev-btn").disabled = data.page <= 1;
    $("pairs-next-btn").disabled = data.page >= data.total_pages;
  }

  function renderPairDetail(p) {
    $("pair-detail-card").classList.remove("hidden");
    $("pair-detail-title").textContent = `Pair Detail — ${p.sample_id}`;

    const priorBlock = p.prior_prompt
      ? `<div class="detail-box"><h4>Turn 1 Context (Prior Prompt &amp; Responses)</h4><p><strong>Prompt:</strong></p><pre class="pre-wrap">${escapeHtml(p.prior_prompt)}</pre><p><strong>Prior Response A:</strong></p><pre class="pre-wrap">${escapeHtml(p.prior_response_a)}</pre><p><strong>Prior Response B:</strong></p><pre class="pre-wrap">${escapeHtml(p.prior_response_b)}</pre></div>`
      : "";

    const textBlock = p.has_text
      ? `${priorBlock}
         <div class="detail-box" style="margin-top:0.75rem"><h4>Prompt (Turn ${escapeHtml(p.turn || 1)})</h4><pre class="pre-wrap">${escapeHtml(p.prompt)}</pre></div>
         <div class="detail-grid">
           <div class="detail-box"><h4>Response A ${p.model_a ? `(${escapeHtml(p.model_a)})` : ""} &middot; ${escapeHtml(p.len_a)} chars</h4><pre class="pre-wrap">${escapeHtml(p.response_a)}</pre></div>
           <div class="detail-box"><h4>Response B ${p.model_b ? `(${escapeHtml(p.model_b)})` : ""} &middot; ${escapeHtml(p.len_b)} chars</h4><pre class="pre-wrap">${escapeHtml(p.response_b)}</pre></div>
         </div>`
      : `<div class="banner banner-warn">Prompt/response text not found in the configured <code>--data-dir</code> for this sample ID. Showing judge verdicts and raw model outputs below.</div>`;

    $("pair-detail-body").innerHTML = `
      <div class="kpi-grid">
        <div class="kpi"><div class="kpi-label">Human Ground Truth</div><div class="kpi-value">${escapeHtml(p.human_winner)}</div></div>
        <div class="kpi"><div class="kpi-label">Forward (A/B)</div><div class="kpi-value">${escapeHtml(p.forward.canonical_winner)}</div></div>
        <div class="kpi"><div class="kpi-label">Swapped (B/A)</div><div class="kpi-value">${escapeHtml(p.swapped.canonical_winner)}</div></div>
        <div class="kpi"><div class="kpi-label">Consistent</div><div class="kpi-value">${p.is_consistent ? "Yes" : "No"}</div></div>
      </div>
      ${textBlock}
      <div class="detail-grid">
        <div class="detail-box">
          <h4>Forward (A/B) Raw Output &middot; raw=${escapeHtml(p.forward.raw_winner)} &rarr; canonical=${escapeHtml(p.forward.canonical_winner)}</h4>
          ${p.forward.parse_error ? `<p class="badge badge-bad">${escapeHtml(p.forward.parse_error)}</p>` : ""}
          <pre class="pre-wrap">${escapeHtml(p.forward.raw_output || p.forward.reasoning)}</pre>
        </div>
        <div class="detail-box">
          <h4>Swapped (B/A) Raw Output &middot; raw=${escapeHtml(p.swapped.raw_winner)} &rarr; canonical=${escapeHtml(p.swapped.canonical_winner)}</h4>
          ${p.swapped.parse_error ? `<p class="badge badge-bad">${escapeHtml(p.swapped.parse_error)}</p>` : ""}
          <pre class="pre-wrap">${escapeHtml(p.swapped.raw_output || p.swapped.reasoning)}</pre>
        </div>
      </div>
    `;
    $("pair-detail-card").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function loadSelectedRun() {
    if (!state.selectedRunId) return;
    $("pair-detail-card").classList.add("hidden");
    state.pairPage = 1;
    const detail = await fetchJson(`/api/runs/${encodeURIComponent(state.selectedRunId)}`);
    state.selectedRunDetail = detail;
    renderRunDetail(detail);
    await loadPairs();
  }

  async function runDiff() {
    const runA = $("diff-run-a").value;
    const runB = $("diff-run-b").value;
    if (!runA || !runB) return;
    const onlyDiff = $("diff-only-toggle").checked ? "true" : "false";
    const params = new URLSearchParams({
      run_a: runA,
      run_b: runB,
      only_differences: onlyDiff,
      page: String(state.diffPage),
      page_size: String(state.diffPageSize),
    });
    const data = await fetchJson(`/api/diff?${params.toString()}`);
    state.diffPage = data.page || 1;
    $("diff-col-a").textContent = `${runA} (AB / BA)`;
    $("diff-col-b").textContent = `${runB} (AB / BA)`;

    const s = data.summary || {};
    $("diff-summary").innerHTML = [
      ["Shared Pairs", data.shared_pairs],
      ["Both Correct", s.both_correct ?? 0],
      [`Only ${runA} Correct`, s.a_only_correct ?? 0],
      [`Only ${runB} Correct`, s.b_only_correct ?? 0],
      ["Both Wrong", s.both_wrong ?? 0],
    ]
      .map(([k, v]) => `<div class="kpi"><div class="kpi-label">${escapeHtml(k)}</div><div class="kpi-value">${escapeHtml(v)}</div></div>`)
      .join("");

    const total = data.total ?? data.pairs.length;
    const totalPages = data.total_pages ?? 1;
    $("diff-pagination-info").textContent = `Showing ${data.pairs.length} of ${total} pairs (page ${state.diffPage} of ${totalPages})`;
    $("diff-prev-btn").disabled = state.diffPage <= 1;
    $("diff-next-btn").disabled = state.diffPage >= totalPages;

    const tbody = $("diff-tbody");
    if (!data.pairs.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--muted)">No matching pairs to display for these two runs.</td></tr>`;
      return;
    }
    const outcomeBadge = {
      both_correct: `<span class="badge badge-ok">both correct</span>`,
      a_only_correct: `<span class="badge badge-info">only A correct</span>`,
      b_only_correct: `<span class="badge badge-purple">only B correct</span>`,
      both_wrong: `<span class="badge badge-bad">both wrong</span>`,
    };
    tbody.innerHTML = data.pairs
      .map(
        (p) => `
          <tr>
            <td><code>${escapeHtml(p.sample_id)}</code></td>
            <td>${escapeHtml(p.category || "—")}</td>
            <td><strong>${escapeHtml(p.human_winner)}</strong></td>
            <td>${escapeHtml(p.run_a.forward_winner)} / ${escapeHtml(p.run_a.swapped_winner)}</td>
            <td>${escapeHtml(p.run_b.forward_winner)} / ${escapeHtml(p.run_b.swapped_winner)}</td>
            <td>${outcomeBadge[p.outcome] || escapeHtml(p.outcome)}</td>
          </tr>
        `
      )
      .join("");
  }

  async function loadAll() {
    const data = await fetchJson("/api/runs");
    state.runs = data.runs || [];
    state.warnings = data.warnings || [];
    state.resultsDir = data.results_dir || "";
    state.exists = Boolean(data.exists);

    $("results-dir-label").textContent = state.resultsDir;
    renderWarnings();

    const emptyEl = $("empty-state");
    const hasRuns = state.runs.length > 0;
    emptyEl.classList.toggle("hidden", hasRuns);
    document.querySelectorAll(".tab-panel").forEach((el) => {
      if (!hasRuns) el.classList.add("hidden");
    });

    if (!hasRuns) {
      $("empty-state-message").textContent = state.exists
        ? `No valid evaluated runs were found in "${state.resultsDir}". Run 'llm-judge evaluate' on a completed run to generate summary.json.`
        : `The results directory "${state.resultsDir}" does not exist yet. Run the pipeline to generate results.`;
      return;
    }

    switchTab(document.querySelector(".tab.active")?.dataset.tab || "overview");
    populateFilterDropdowns();
    renderRunsTable();
    await loadSelectedRun();
  }

  function bindEvents() {
    const safeRun = (fn) => () => {
      Promise.resolve(fn()).catch((err) => showError(err.message || String(err)));
    };

    document.querySelectorAll(".tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    $("refresh-btn").addEventListener("click", safeRun(loadAll));
    $("filter-benchmark").addEventListener("change", () => renderRunsTable());
    $("filter-model").addEventListener("change", () => renderRunsTable());

    document.querySelectorAll("#runs-table th[data-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (state.sortKey === key) {
          state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
        } else {
          state.sortKey = key;
          state.sortDir = "desc";
        }
        renderRunsTable();
      });
    });

    $("inspector-run-select").addEventListener("change", (e) => {
      state.selectedRunId = e.target.value;
      safeRun(loadSelectedRun)();
    });

    document.querySelectorAll("#pair-filter-pills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        document.querySelectorAll("#pair-filter-pills .pill").forEach((p) => p.classList.remove("active"));
        pill.classList.add("active");
        state.pairFilter = pill.dataset.filter;
        state.pairPage = 1;
        safeRun(loadPairs)();
      });
    });

    $("pair-category-select").addEventListener("change", (e) => {
      state.pairCategory = e.target.value;
      state.pairPage = 1;
      safeRun(loadPairs)();
    });

    $("pair-pref-select").addEventListener("change", (e) => {
      state.pairPref = e.target.value;
      state.pairPage = 1;
      safeRun(loadPairs)();
    });

    $("pair-search-input").addEventListener("input", (e) => {
      state.pairSearch = e.target.value;
      state.pairPage = 1;
      if (state.searchTimer) clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => {
        safeRun(loadPairs)();
      }, 200);
    });

    $("pairs-prev-btn").addEventListener("click", () => {
      if (state.pairPage > 1) {
        state.pairPage -= 1;
        safeRun(loadPairs)();
      }
    });

    $("pairs-next-btn").addEventListener("click", () => {
      state.pairPage += 1;
      safeRun(loadPairs)();
    });

    $("pair-detail-close").addEventListener("click", () => {
      $("pair-detail-card").classList.add("hidden");
    });

    $("diff-compare-btn").addEventListener("click", () => {
      state.diffPage = 1;
      safeRun(runDiff)();
    });

    $("diff-prev-btn").addEventListener("click", () => {
      if (state.diffPage > 1) {
        state.diffPage -= 1;
        safeRun(runDiff)();
      }
    });

    $("diff-next-btn").addEventListener("click", () => {
      state.diffPage += 1;
      safeRun(runDiff)();
    });
  }

  bindEvents();
  loadAll().catch((err) => {
    console.error("Dashboard load failed:", err);
    showError(err.message || "Failed to load dashboard data.");
  });
})();
