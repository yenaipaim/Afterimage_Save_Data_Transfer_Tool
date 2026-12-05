/* BKGame 前端：拖入备份 -> 核对槽位 -> 写入 */
(function () {
  'use strict';

  var state = { token: null, busy: false, slots: [] };

  function $(id) { return document.getElementById(id); }

  function fmtBytes(n) {
    if (n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + ' MB';
    if (n >= 1024) return (n / 1024).toFixed(1) + ' KB';
    return n + ' B';
  }

  function group(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  function clearError() {
    var box = $('error');
    box.hidden = true;
    box.textContent = '';
  }

  function showError(message) {
    var box = $('error');
    box.textContent = message;
    box.hidden = false;
  }

  function setBusy(busy) {
    state.busy = busy;
    $('installBtn').disabled = busy || !state.token;
    document.body.style.cursor = busy ? 'progress' : '';
  }

  function reset() {
    clearError();
    $('result').hidden = true;
    $('slots').textContent = '';
    $('notes').textContent = '';
    state.token = null;
    state.slots = [];
    setBusy(false);
  }

  function startLoading() {
    reset();
    $('panel').hidden = false;
    $('skeleton').hidden = false;
    $('slotCount').textContent = '...';
    $('installBtn').disabled = true;
  }

  function row(index, slot) {
    var li = document.createElement('li');
    li.className = 'slot';
    li.style.setProperty('--i', String(index));

    var idx = document.createElement('span');
    idx.className = 'idx';
    idx.textContent = ('0' + (index + 1)).slice(-2);

    var name = document.createElement('span');
    name.className = 'name';
    name.appendChild(document.createTextNode(slot.dest));
    var small = document.createElement('small');
    small.textContent = (slot.dlc ? 'DLC · ' : '') + '已校验';
    name.appendChild(small);

    var size = document.createElement('span');
    size.className = 'size';
    size.textContent = group(slot.bytes) + ' B';

    var flag = document.createElement('span');
    flag.className = 'flag ' + (slot.replaced ? '' : 'is-new') + (slot.dlc ? ' is-dlc' : '');
    flag.textContent = slot.replaced ? '覆盖' : '新增';

    li.appendChild(idx);
    li.appendChild(name);
    li.appendChild(size);
    li.appendChild(flag);
    return li;
  }

  function markLoaded(fileName) {
    var drop = document.getElementById('drop');
    drop.classList.add('has-file');
    document.getElementById('dropTitle').textContent = fileName;
    document.getElementById('dropSub').textContent = '已载入 · 点击或拖入其他备份可以替换';
  }

  function renderInspect(data) {
    state.token = data.token;
    markLoaded(data.sourceName);
    state.slots = data.slots || [];
    $('skeleton').hidden = true;
    $('slotCount').textContent = String(state.slots.length);

    var list = $('slots');
    list.textContent = '';
    state.slots.forEach(function (slot, i) { list.appendChild(row(i, slot)); });

    var notes = [];
    if (data.notes && data.notes.length) notes = notes.concat(data.notes);
    if (data.warnings && data.warnings.length) notes = notes.concat(data.warnings);
    notes.push('文件 ' + data.sourceName + ' · ' + fmtBytes(data.bytes));
    $('notes').textContent = notes.join('\n');

    $('panel').hidden = false;
    setBusy(false);
    $('installBtn').disabled = false;
  }

  function renderResult(data) {
    var box = $('result');
    box.textContent = '';

    var head = document.createElement('div');
    head.className = 'result-head';
    var title = document.createElement('strong');
    title.textContent = data.dryRun ? '演练完成' : '已写入';
    var count = document.createElement('span');
    count.className = 'ok';
    count.textContent = data.written.length + ' 个存档';
    head.appendChild(title);
    head.appendChild(count);
    box.appendChild(head);

    data.written.forEach(function (item, i) {
      var r = document.createElement('div');
      r.className = 'result-row';
      r.style.setProperty('--i', String(i));

      var left = document.createElement('span');
      left.textContent = item.dest + (item.replaced ? '（覆盖原来的档）' : '（新增）');
      var right = document.createElement('span');
      right.className = 'right';
      right.textContent = group(item.bytes) + ' B · ' + item.sha;

      r.appendChild(left);
      r.appendChild(right);
      box.appendChild(r);
    });

    if (data.backup) {
      var b = document.createElement('p');
      b.className = 'backup';
      b.textContent = '原来那份已经备份到：' + data.backup;
      box.appendChild(b);
    }

    var t = document.createElement('p');
    t.className = 'backup';
    t.textContent = data.dryRun
      ? '演练模式没有写任何文件。关掉开关再点一次即可真正写入。'
      : '目标目录：' + data.target;
    box.appendChild(t);

    box.hidden = false;
    $('installBtn').textContent = data.dryRun ? '写入电脑存档' : '再写入一次';
    box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function upload(file) {
    if (!file) return;
    if (state.busy) return;
    clearError();
    $('result').hidden = true;
    startLoading();
    setBusy(true);

    fetch('/api/inspect?name=' + encodeURIComponent(file.name), {
      method: 'POST',
      headers: { 'Content-Type': 'application/octet-stream' },
      body: file
    })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
          return data;
        });
      })
      .then(renderInspect)
      .catch(function (err) {
        $('panel').hidden = true;
        showError(err.message);
        setBusy(false);
      });
  }

  function install() {
    if (!state.token || state.busy) return;
    clearError();
    setBusy(true);
    $('installBtn').textContent = '写入中';

    fetch('/api/install', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: state.token, dryRun: $('dryRun').checked })
    })
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
          return data;
        });
      })
      .then(function (data) {
        renderResult(data);
        setBusy(false);
      })
      .catch(function (err) {
        showError(err.message);
        if (!state.token) $('installBtn').disabled = true;
        setBusy(false);
        $('installBtn').textContent = '写入电脑存档';
      });
  }

  function boot() {
    fetch('/api/state')
      .then(function (r) { return r.json(); })
      .then(function (data) {
        $('ver').textContent = 'v' + data.version;
        $('targetPath').textContent = data.target;
        $('platform').textContent = data.platform;
        $('revealBtn').disabled = false;
        if (data.gameRunning) {
          showError('检测到心渊梦境正在运行。先退出游戏再写入，否则退出时会被游戏覆盖。');
        }
      })
      .catch(function () {
        $('targetPath').textContent = '无法读取';
      });

    var drop = $('drop');
    var input = $('fileInput');

    ['dragenter', 'dragover'].forEach(function (type) {
      drop.addEventListener(type, function (e) {
        e.preventDefault();
        drop.classList.add('is-over');
      });
    });

    ['dragleave', 'dragend'].forEach(function (type) {
      drop.addEventListener(type, function () { drop.classList.remove('is-over'); });
    });

    drop.addEventListener('drop', function (e) {
      e.preventDefault();
      drop.classList.remove('is-over');
      var file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      upload(file);
    });

    input.addEventListener('change', function () {
      upload(input.files && input.files[0]);
      input.value = '';
    });

    document.addEventListener('dragover', function (e) { e.preventDefault(); });
    document.addEventListener('drop', function (e) { e.preventDefault(); });

    $('installBtn').addEventListener('click', install);
    $('installBtn').disabled = true;

    $('revealBtn').addEventListener('click', function () {
      fetch('/api/reveal', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })
        .catch(function () {});
    });
  }

  document.addEventListener('DOMContentLoaded', boot);
})();
