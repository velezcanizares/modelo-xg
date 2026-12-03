/* Orden opcional de las tablas de rankings (mejora progresiva): sin JavaScript la tabla ya viene ordenada y se lee igual. */
(function () {
  var tablas = document.querySelectorAll('table.ordenable');
  Array.prototype.forEach.call(tablas, function (t) {
    var cuerpo = t.tBodies[0];
    var cab = t.tHead.rows[0].cells;
    var primera = cuerpo.rows[0];
    if (!primera) { return; }
    function valor(fila, i) {
      var v = parseFloat(fila.cells[i].getAttribute('data-v'));
      return isNaN(v) ? -Infinity : v;
    }
    function ordenar(i, boton) {
      var desc = !(cab[i].getAttribute('aria-sort') === 'descending');
      var filas = Array.prototype.slice.call(cuerpo.rows);
      filas.sort(function (a, b) { return desc ? valor(b, i) - valor(a, i) : valor(a, i) - valor(b, i); });
      filas.forEach(function (f, n) { f.cells[0].textContent = n + 1; cuerpo.appendChild(f); });
      Array.prototype.forEach.call(cab, function (th) { th.removeAttribute('aria-sort'); });
      cab[i].setAttribute('aria-sort', desc ? 'descending' : 'ascending');
    }
    Array.prototype.forEach.call(cab, function (th, i) {
      if (!primera.cells[i].hasAttribute('data-v')) { return; }
      var boton = document.createElement('button');
      boton.type = 'button';
      boton.textContent = th.textContent;
      th.textContent = '';
      th.appendChild(boton);
      if (th.getAttribute('data-orden') === 'desc') { th.setAttribute('aria-sort', 'descending'); }
      boton.addEventListener('click', function () { ordenar(i, boton); });
    });
  });
}());
