// ===== 视图管理 =====
function showView(id) {
  document.querySelectorAll('.view').forEach(function(v) { v.classList.add('hidden'); });
  var e = document.getElementById('view-' + id);
  if (e) e.classList.remove('hidden');
}

function loadList() {
  var c = document.getElementById('review-list');
  c.innerHTML = '<div class="loading"><div class="spinner"></div>加载中...</div>';
  fetch('/api/reviews').then(function(r) { return r.json(); }).then(function(list) {
    if (!list || list.length === 0) { c.innerHTML = '<div class="empty-state"><h3>还没有审查记录</h3></div>'; return; }
    list.sort(function(a, b) { return (b.updated_at || '').localeCompare(a.updated_at || ''); });
    var h = '<div class="review-grid">';
    list.forEach(function(r) {
      var sc = r.status === '已完成' ? 'badge-complete' : 'badge-draft';
      var rc = { '高': 'badge-risk-high', '中': 'badge-risk-medium', '低': 'badge-risk-low' }[r.overall_risk || ''] || '';
      h += '<div class="review-card"><div class="review-card-main"><div class="review-card-title">' + (r.project_name || '未命名项目') +
        ' <span class="badge ' + sc + '">' + r.status + '</span>' + (rc ? ' <span class="badge ' + rc + '">风险:' + r.overall_risk + '</span>' : '') +
        '</div><div class="review-card-meta">' + (r.file_name ? '<span>文件:' + r.file_name + '</span>' : '') +
        (r.supplier_source ? '<span>来源:' + r.supplier_source + '</span>' : '') +
        '<span>更新:' + (r.updated_at || '') + '</span></div></div>' +
        '<div class="review-card-actions"><button class="btn btn-sm btn-secondary" onclick="openDetail(\'' + r.id + '\')">查看</button>' +
        '<button class="btn btn-sm btn-primary" onclick="openReport(\'' + r.id + '\')">报告</button>' +
        '<button class="btn btn-sm btn-danger" onclick="delReview(\'' + r.id + '\')">删除</button></div></div>';
    });
    c.innerHTML = h + '</div>';
  }).catch(function() { c.innerHTML = '<p style="color:red;padding:20px">加载失败</p>'; });
}

function openDetail(id) {
  showView('detail');
  var c = document.getElementById('detail-content');
  c.innerHTML = '<p style="padding:20px">加载中...</p>';
  fetch('/api/reviews/' + id).then(function(r) { return r.json(); }).then(function(d) {
    var chk = d.result && d.result.checklist;
    var h = '<div class="card"><div class="card-body"><div style="display:flex;justify-content:space-between;align-items:center">' +
      '<h3>' + (d.project_name || '审查结果') + '</h3>' +
      '<button class="btn btn-sm btn-secondary" onclick="showView(\'dash\');loadList()">← 返回</button></div>' +
      '<p>状态:' + d.status + '<br>更新:' + (d.updated_at || '') +
      (d.procurement_method ? ' | 采购方式:' + d.procurement_method : '') +
      (d.supplier_source ? ' | 来源:' + d.supplier_source : '') +
      (d.file_name ? '<br><a href="/api/download/" + id + "">📄下载</a>' : '') + '</p></div></div>';
    // 金额对比
    var est = d.estimate_amount || '', bud = d.budget_amount || '', con = d.contract_price || '';
    if (est || bud || con) {
      h += '<div class="card" style="margin-bottom:12px"><div class="card-header">💰 金额对比</div><div class="card-body">';
      if (est) h += '<div style="margin-bottom:6px"><strong>估算:</strong> ' + est + '</div>';
      if (bud) h += '<div style="margin-bottom:6px"><strong>预算:</strong> ' + bud + '</div>';
      if (con) h += '<div style="margin-bottom:6px"><strong>合同价:</strong> ' + con + '</div>';
      if (con && bud) { var cv = parseFloat(con.replace(/[^\d.]/g, '')) || 0; var bv = parseFloat(bud.replace(/[^\d.]/g, '')) || 0; if (cv > bv) h += '<div style="color:#dc2626;font-size:13px">⚠️ 合同价超过预算</div>'; }
      h += '</div></div>';
    }
    if (chk) {
      h += '<div class="card"><div class="card-body"><h4>审查结果</h4><p>风险:' + (chk.overall_risk || 'N/A') + ' | 共' + (chk.summary ? chk.summary.total_items : 0) + '项</p>' +
        '<p>合规:' + (chk.summary ? chk.summary.compliant : 0) + ' | 不合规:' + (chk.summary ? chk.summary.non_compliant : 0) +
        ' | 待确认:' + (chk.summary ? chk.summary.pending : 0) + '</p></div></div>';
      if (chk.key_findings && chk.key_findings[0]) { h += '<div class="card"><div class="card-body"><h4>风险发现</h4><ul>'; chk.key_findings.forEach(function(f) { if (f) h += '<li>' + f + '</li>'; }); h += '</ul></div></div>'; }
      if (chk.recommendations && chk.recommendations[0]) { h += '<div class="card"><div class="card-body"><h4>建议</h4><ul>'; chk.recommendations.forEach(function(f) { if (f) h += '<li>' + f + '</li>'; }); h += '</ul></div></div>'; }
      if (chk.sections) {
        chk.sections.forEach(function(sec) {
          h += '<div class="card" style="margin-bottom:12px"><div class="card-header">' + (sec.name || '') + '</div><div class="card-body">';
          if (sec.items) {
            sec.items.forEach(function(item) {
              h += '<div style="padding:8px 0;border-bottom:1px solid #eee">' +
                '<div style="font-weight:500">' + (item.seq || '') + '. ' + (item.title || '') + '</div>' +
                '<div style="color:#666;font-size:13px">判断标准:' + (item.standard || '') + '</div>' +
                '<div style="color:#d97706;font-size:13px">' + (item.issue || '') + '</div>' +
                '<div style="color:#2563eb;font-size:13px">' + (item.suggestion || '') + '</div></div>';
            });
          }
          h += '</div></div>';
        });
      }
    }
    c.innerHTML = h;
  }).catch(function(e) { c.innerHTML = '<p style="color:red;padding:20px">加载失败:' + e.message + '</p>'; });
}

function openReport(id) {
  showView('report');
  var c = document.getElementById('report-content');
  c.innerHTML = '<p>加载中...</p>';
  fetch('/api/reviews/' + id).then(function(r) { return r.json(); }).then(function(d) {
    var chk = d.result && d.result.checklist;
    var h = '<div style="max-width:800px;margin:0 auto"><h2>' + (d.project_name || '审查报告') + '</h2><p>状态:' + d.status + ' | 更新:' + (d.updated_at || '') + '</p><hr>';
    if (chk) {
      h += '<p>风险:' + (chk.overall_risk || 'N/A') + ' | 共' + (chk.summary ? chk.summary.total_items : 0) + '项</p>' +
        '<p>合规:' + (chk.summary ? chk.summary.compliant : 0) + ' | 不合规:' + (chk.summary ? chk.summary.non_compliant : 0) + ' | 待确认:' + (chk.summary ? chk.summary.pending : 0) + '</p>';
      if (chk.key_findings && chk.key_findings[0]) { h += '<h4>风险发现</h4><ul>'; chk.key_findings.forEach(function(f) { if (f) h += '<li>' + f + '</li>'; }); h += '</ul>'; }
      if (chk.recommendations && chk.recommendations[0]) { h += '<h4>建议</h4><ul>'; chk.recommendations.forEach(function(f) { if (f) h += '<li>' + f + '</li>'; }); h += '</ul>'; }
    }
    c.innerHTML = h + '</div>';
  }).catch(function() { c.innerHTML = '<p style="color:red">加载失败</p>'; });
}

function delReview(id) {
  if (!confirm('确认删除？')) return;
  fetch('/api/reviews/' + id, { method: 'DELETE' }).then(loadList).catch(function() { alert('删除失败'); });
}

function goToNew() {
  showView('new');
  document.getElementById('fileInput').value = '';
  document.getElementById('startBtn').disabled = true;
  document.getElementById('status').classList.add('hidden');
  window._file = null;
  window._reviewId = null;
}

document.getElementById('fileInput').onchange = function() {
  if (this.files.length) {
    window._file = this.files[0];
    document.getElementById('startBtn').disabled = false;
  }
};

async function startReview() {
  var f = window._file;
  if (!f) return;
  var s = document.getElementById('status');
  s.classList.remove('hidden');
  s.innerHTML = '🔄 上传中...';
  try {
    var inputs = document.querySelectorAll('[name]');
    var basic = {};
    inputs.forEach(function(inp) { basic[inp.name] = inp.value || ''; });
    var revType = document.querySelector('input[name="review_type"]:checked');
    var reviewType = revType ? revType.value : 'procurement';
    var createData = { project_name: basic.project_name || '未命名项目', supplier: basic.supplier,
      estimate_amount: basic.estimate_amount, budget_amount: basic.budget_amount,
      contract_price: basic.contract_price, procurement_method: basic.procurement_method,
      contract_type: basic.contract_type, reviewer: basic.reviewer,
      supplier_source: basic.supplier_source, review_type: reviewType };
    var cr = await fetch('/api/reviews', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(createData) });
    var review = await cr.json();
    window._reviewId = review.id;
    var fd = new FormData();
    fd.append('file', f);
    fd.append('review_id', review.id);
    var up = await fetch('/api/upload', { method: 'POST', body: fd });
    var upData = await up.json();
    s.innerHTML = '🔄 AI 分析中...';
    var linkedId = document.getElementById('linkedSelect') ? document.getElementById('linkedSelect').value : '';
    var ar = await fetch('/api/analyze', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ review_id: review.id, file_path: upData.ok ? upData.file_path : '', review_type: reviewType, linked_review_id: linkedId, basic_info: basic }) });
    var result = await ar.json();
    s.innerHTML = '✅ 审查完成！';
    openDetail(review.id);
  } catch (e) {
    s.innerHTML = '❌ 审查失败:' + e.message;
  }
}

// 审查类型切换
document.addEventListener('change', function(e) {
  if (e.target && e.target.name === 'review_type') {
    document.querySelectorAll('input[name="review_type"]').forEach(function(r) {
      var lbl = r.closest('label');
      if (lbl) { lbl.style.borderColor = r.checked ? '#1a56db' : '#d1d5db'; lbl.style.background = r.checked ? '#e8effd' : ''; }
    });
    var ls = document.getElementById('linkedSection');
    if (e.target.value === 'contract') { ls.style.display = ''; loadLinkedReviews(); } else { ls.style.display = 'none'; }
  }
});

function loadLinkedReviews() {
  fetch('/api/reviews').then(function(r) { return r.json(); }).then(function(list) {
    var sel = document.getElementById('linkedSelect');
    sel.innerHTML = '<option value="">-- 不关联 --</option>';
    if (list) list.forEach(function(r) { if (r.status === '已完成') { var o = document.createElement('option'); o.value = r.id; o.textContent = r.project_name || '未命名项目'; sel.appendChild(o); } });
  }).catch(function() {});
}

function showSettings(id) {
  var m = document.getElementById('settingsModal');
  if (m) m.classList.remove('hidden');
  fetch('/api/reviews/' + id).then(function(r) { return r.json(); }).then(function(d) {
    var b = document.getElementById('settingsBody');
    b.innerHTML = '<div class="form-group"><label>项目名称</label><input id="sName" class="form-control" value="' + (d.project_name || '') + '"></div>' +
      '<div class="form-group"><label>供应商</label><input id="sSupplier" class="form-control" value="' + (d.supplier || '') + '"></div>' +
      '<div class="form-group"><label>估算金额</label><input id="sEst" class="form-control" value="' + (d.estimate_amount || '') + '"></div>' +
      '<div class="form-group"><label>预算金额</label><input id="sBud" class="form-control" value="' + (d.budget_amount || '') + '"></div>' +
      '<div class="form-group"><label>合同价</label><input id="sCon" class="form-control" value="' + (d.contract_price || '') + '"></div>' +
      '<button class="btn btn-primary" onclick="saveSettings(\'' + id + '\')">保存</button>';
  }).catch(function() {});
  window._settingsId = id;
}

function saveSettings(id) {
  var data = { project_name: document.getElementById('sName').value, supplier: document.getElementById('sSupplier').value,
    estimate_amount: document.getElementById('sEst').value, budget_amount: document.getElementById('sBud').value,
    contract_price: document.getElementById('sCon').value };
  fetch('/api/reviews/' + id, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
    .then(function() { closeSettings(); openDetail(id); }).catch(function() { alert('保存失败'); });
}

function closeSettings() {
  document.getElementById('settingsModal').classList.add('hidden');
}

loadList();
