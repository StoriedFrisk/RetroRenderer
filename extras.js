// Optional ES3 enhancements. Links, paging and theme selection work without JS.
(function () {
  var banner = document.getElementById("banner");
  var guide = document.getElementById("guide");
  var age = document.getElementById("age");
  var lines = ["今天从哪一篇读起呢？", "想按时间读的话，点上面的归档。", "晚上好，试试看深色模式吧。", "读到一半，可以直接收藏这一页哦。"];
  var count = 0;
  if (banner) {
    var first = banner.src;
    var second = first.replace(/banner\.jpg$/, "banner-en.jpg");
    var english = false;
    window.setInterval(function () {
      english = !english;
      banner.src = english ? second : first;
    }, 6500);
  }
  if (guide) {
    guide.onclick = function () {
      count = (count + 1) % lines.length;
      document.getElementById("message").firstChild.nodeValue = lines[count];
      return false;
    };
  }
  if (age) {
    var days = Math.floor((new Date().getTime() - Date.UTC(2024,7,6,16)) / 86400000);
    if (days >= 0) { age.firstChild.nodeValue = "本站已经陪伴我 " + days + " 天"; }
  }
}());
