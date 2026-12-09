/* 民用爆炸品企业服务管理平台 · 演示版交互与轻量图表 */
(function () {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';

  function svgEl(tag, attrs) {
    var el = document.createElementNS(NS, tag);
    for (var key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        el.setAttribute(key, attrs[key]);
      }
    }
    return el;
  }

  function readSource(el) {
    var id = el.getAttribute('data-source');
    if (!id) return null;
    var node = document.getElementById(id);
    if (!node) return null;
    try {
      return JSON.parse(node.textContent);
    } catch (e) {
      return null;
    }
  }

  function renderDonut(el, data) {
    if (!data || !data.length) return;
    var total = data.reduce(function (sum, item) { return sum + item.value; }, 0);
    var size = 190;
    var r = 72;
    var cx = size / 2;
    var cy = size / 2;
    var stroke = 22;
    var circumference = 2 * Math.PI * r;

    var svg = svgEl('svg', { viewBox: '0 0 ' + size + ' ' + size, class: 'donut-chart' });
    svg.appendChild(svgEl('circle', {
      cx: cx, cy: cy, r: r, fill: 'none', stroke: '#eef2f8', 'stroke-width': stroke
    }));

    var offset = 0;
    data.forEach(function (item) {
      if (!item.value) return;
      var length = circumference * item.value / (total || 1);
      var circle = svgEl('circle', {
        cx: cx, cy: cy, r: r, fill: 'none', stroke: item.color, 'stroke-width': stroke,
        'stroke-dasharray': Math.max(length - 3, 0) + ' ' + circumference,
        'stroke-dashoffset': -offset,
        transform: 'rotate(-90 ' + cx + ' ' + cy + ')',
        'stroke-linecap': 'butt'
      });
      svg.appendChild(circle);
      offset += length;
    });

    var totalText = svgEl('text', {
      x: cx, y: cy - 2, 'text-anchor': 'middle', class: 'donut-total'
    });
    totalText.textContent = total;
    svg.appendChild(totalText);
    var label = svgEl('text', {
      x: cx, y: cy + 18, 'text-anchor': 'middle', class: 'donut-center'
    });
    label.textContent = '产品总数';
    svg.appendChild(label);
    el.appendChild(svg);
  }

  function renderLine(el, data) {
    if (!data || !data.labels) return;
    var seriesConfig;
    try {
      seriesConfig = JSON.parse(el.getAttribute('data-series') || '[]');
    } catch (e) {
      seriesConfig = [];
    }
    var labels = data.labels;
    var series = seriesConfig.map(function (cfg) {
      return {
        name: cfg.name,
        color: cfg.color,
        data: (data[cfg.key] || []).slice()
      };
    });
    if (!series.length || !labels.length) return;

    var width = 680;
    var height = 250;
    var pad = { left: 42, right: 16, top: 18, bottom: 30 };
    var plotW = width - pad.left - pad.right;
    var plotH = height - pad.top - pad.bottom;

    var max = 0;
    series.forEach(function (s) {
      s.data.forEach(function (v) { if (v > max) max = v; });
    });
    max = max || 10;
    var step = Math.pow(10, Math.floor(Math.log10(max)));
    var niceMax = Math.ceil(max / step) * step;
    if (niceMax < 10) niceMax = 10;

    var svg = svgEl('svg', {
      viewBox: '0 0 ' + width + ' ' + height,
      class: 'chart-box-svg',
      preserveAspectRatio: 'none'
    });

    var grid = svgEl('g', { class: 'chart-grid' });
    var axis = svgEl('g', { class: 'chart-axis' });
    for (var i = 0; i <= 4; i++) {
      var y = pad.top + plotH * i / 4;
      grid.appendChild(svgEl('line', { x1: pad.left, y1: y, x2: width - pad.right, y2: y }));
      var label = svgEl('text', { x: 6, y: y + 3 });
      label.textContent = Math.round(niceMax * (4 - i) / 4);
      axis.appendChild(label);
    }
    svg.appendChild(grid);
    svg.appendChild(axis);

    function xAt(index) {
      return pad.left + (labels.length === 1 ? plotW / 2 : plotW * index / (labels.length - 1));
    }
    function yAt(value) {
      return pad.top + plotH - plotH * value / niceMax;
    }

    var xStep = Math.ceil(labels.length / 7);
    var xAxis = svgEl('g', { class: 'chart-axis' });
    labels.forEach(function (label, index) {
      if (index % xStep !== 0 && index !== labels.length - 1) return;
      var text = svgEl('text', {
        x: xAt(index), y: height - 10, 'text-anchor': 'middle'
      });
      text.textContent = label;
      xAxis.appendChild(text);
    });
    svg.appendChild(xAxis);

    series.forEach(function (s, sIndex) {
      var points = s.data.map(function (value, index) {
        return xAt(index) + ',' + yAt(value);
      }).join(' ');
      if (sIndex === 0) {
        var area = 'M' + xAt(0) + ',' + (pad.top + plotH) + ' L' +
          s.data.map(function (value, index) {
            return xAt(index) + ',' + yAt(value);
          }).join(' L') + ' L' + xAt(s.data.length - 1) + ',' + (pad.top + plotH) + ' Z';
        svg.appendChild(svgEl('path', {
          d: area, fill: s.color, 'fill-opacity': '0.08', stroke: 'none'
        }));
      }
      svg.appendChild(svgEl('polyline', {
        points: points, fill: 'none', stroke: s.color, 'stroke-width': 2.4,
        'stroke-linejoin': 'round', 'stroke-linecap': 'round'
      }));
      s.data.forEach(function (value, index) {
        svg.appendChild(svgEl('circle', {
          cx: xAt(index), cy: yAt(value), r: 2.6, fill: '#fff', stroke: s.color, 'stroke-width': 2
        }));
      });
    });

    el.appendChild(svg);
  }

  function renderBars(el, data) {
    if (!data || !data.length) return;
    var max = 0;
    data.forEach(function (item) { if (item.value > max) max = item.value; });
    max = max || 1;
    var list = document.createElement('div');
    list.className = 'hbar-list';
    data.forEach(function (item) {
      var row = document.createElement('div');
      row.className = 'hbar-row';

      var label = document.createElement('div');
      label.className = 'hbar-label';
      label.title = item.label;
      label.textContent = item.label;

      var track = document.createElement('div');
      track.className = 'hbar-track';
      var fill = document.createElement('div');
      fill.className = 'hbar-fill';
      fill.style.width = Math.max(item.value / max * 100, 2) + '%';
      if (el.getAttribute('data-color')) fill.style.background = el.getAttribute('data-color');
      track.appendChild(fill);

      var value = document.createElement('div');
      value.className = 'hbar-value';
      value.textContent = item.value;

      row.appendChild(label);
      row.appendChild(track);
      row.appendChild(value);
      list.appendChild(row);
    });
    el.appendChild(list);
  }

  function renderColumns(el, data) {
    var key = el.getAttribute('data-key');
    var values = data && data[key];
    if (!values) return;
    var labels = data.labels || [];
    var max = 0;
    values.forEach(function (v) { if (v > max) max = v; });
    max = max || 1;
    var wrap = document.createElement('div');
    wrap.className = 'screen-bars';
    values.forEach(function (value, index) {
      var bar = document.createElement('div');
      bar.className = 'screen-bar';
      var col = document.createElement('div');
      col.className = 'col';
      col.style.height = Math.max(value / max * 100, 3) + '%';
      var label = document.createElement('div');
      label.className = 'lb';
      label.textContent = labels[index] || '';
      bar.appendChild(col);
      bar.appendChild(label);
      wrap.appendChild(bar);
    });
    el.appendChild(wrap);
  }

  function renderCharts() {
    var nodes = document.querySelectorAll('[data-chart]');
    Array.prototype.forEach.call(nodes, function (el) {
      var type = el.getAttribute('data-chart');
      var data = readSource(el);
      if (type === 'donut') renderDonut(el, data);
      else if (type === 'line') renderLine(el, data);
      else if (type === 'bars') renderBars(el, data);
      else if (type === 'columns') renderColumns(el, data);
    });
  }

  function animateCounters() {
    var nodes = document.querySelectorAll('[data-count]');
    Array.prototype.forEach.call(nodes, function (el) {
      var target = parseFloat(el.getAttribute('data-count'));
      if (isNaN(target)) return;
      var suffix = el.getAttribute('data-suffix') || '';
      var start = null;
      var duration = 900;
      function frame(ts) {
        if (!start) start = ts;
        var progress = Math.min((ts - start) / duration, 1);
        var eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = Math.round(target * eased);
        if (progress < 1) requestAnimationFrame(frame);
        else el.textContent = target + suffix;
      }
      requestAnimationFrame(frame);
    });
  }

  function updateClock() {
    var node = document.getElementById('screenClock');
    if (!node) return;
    var now = new Date();
    function pad(n) { return n < 10 ? '0' + n : '' + n; }
    node.textContent = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate()) +
      ' ' + pad(now.getHours()) + ':' + pad(now.getMinutes()) + ':' + pad(now.getSeconds());
  }

  function setupToggles() {
    document.addEventListener('click', function (event) {
      var toggle = event.target.closest('[data-toggle]');
      if (toggle) {
        var target = document.querySelector(toggle.getAttribute('data-toggle'));
        if (target) {
          target.hidden = !target.hidden;
          if (!target.hidden) {
            var first = target.querySelector('input, select, textarea');
            if (first) first.focus();
          }
        }
        return;
      }
      var menuBtn = event.target.closest('#menuToggle');
      if (menuBtn) {
        var sidebar = document.getElementById('sidebar');
        if (sidebar) sidebar.classList.toggle('open');
      }
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    renderCharts();
    animateCounters();
    updateClock();
    if (document.getElementById('screenClock')) setInterval(updateClock, 1000);
    setupToggles();
  });
})();
