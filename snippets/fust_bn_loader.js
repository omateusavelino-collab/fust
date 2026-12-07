/* Cole DEPOIS de "var BN={...}; var BN_PROV={...}; var BN_UF={...};" e ANTES dos cálculos.
   Troque USUARIO/REPO. Se o fetch falhar, a página continua com os valores fixos de hoje. */
(function () {
  var URL_JSON = 'https://raw.githubusercontent.com/USUARIO/REPO/main/data/fust_bndes.json';
  var xhr = new XMLHttpRequest();
  xhr.open('GET', URL_JSON, false);          // síncrono: os gráficos já nascem com o dado novo
  try {
    xhr.send(null);
    if (xhr.status !== 200) return;
    var d = JSON.parse(xhr.responseText);
    ['mun','prov','invest','aprov','contr','desemb','escolas','favelas','rurais','erbs',
     'km','lares','acessos','agentes','p1','p2','semProv','anos','aprovAno','porte','mpme']
      .forEach(function (k) { if (d.bn && d.bn[k] != null) BN[k] = d.bn[k]; });
    if (d.bn_uf   && Object.keys(d.bn_uf).length)   BN_UF   = d.bn_uf;
    if (d.bn_prov && Object.keys(d.bn_prov).length) BN_PROV = d.bn_prov;
    BN.pontos = Object.assign({}, BN.pontos, d.bn && d.bn.pontos);
    window.FS_BNDES_ATUALIZADO = d.fonte && d.fonte.atualizacao_modelo_pbi;
  } catch (e) { /* mantém valores fixos */ }
})();
