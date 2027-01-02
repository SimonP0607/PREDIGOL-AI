/*
 * The one program of the public page (UX-624), written inside it: what moves and what answers to a touch. Without it the page is whole - every
 * word, every picture, the lights of 65 % and the questions, which the browser opens by itself.
 */
(function () {
  var d = document;
  d.documentElement.classList.add("js");
  function all(selector) {
    return Array.prototype.slice.call(d.querySelectorAll(selector));
  }

  if ("IntersectionObserver" in window) {
    // what comes into sight rises, once
    var rise = new IntersectionObserver(
      function (seen) {
        seen.forEach(function (e) {
          if (!e.isIntersecting) return;
          e.target.classList.add("in");
          rise.unobserve(e.target);
        });
      },
      { rootMargin: "0px 0px -12% 0px" },
    );
    all(".rise").forEach(function (e) {
      rise.observe(e);
    });
    // at a desk, the phone that stays shows the step in the middle of the window
    var steps = all(".step");
    var screens = all(".stays img");
    var show = function (at) {
      steps.forEach(function (s, i) {
        s.classList.toggle("in", i === at);
      });
      screens.forEach(function (s, i) {
        s.classList.toggle("on", i === at);
      });
    };
    var middle = new IntersectionObserver(
      function (seen) {
        seen.forEach(function (e) {
          if (e.isIntersecting) show(Number(e.target.dataset.step));
        });
      },
      { rootMargin: "-45% 0px -45% 0px" },
    );
    steps.forEach(function (s) {
      middle.observe(s);
    });
    show(0);
  } else {
    all(".rise, .step").forEach(function (e) {
      e.classList.add("in");
    });
  }

  // «Cuenta las luces»: as many lit as times it happened
  var stand = d.querySelector(".stand");
  var lights = all(".stand i");
  function put(name, value) {
    all('[data-put="' + name + '"]').forEach(function (e) {
      e.textContent = value;
    });
  }
  function light(choice) {
    var happened = Number(choice.dataset.happened);
    lights.forEach(function (l) {
      l.classList.toggle("on", Number(l.dataset.n) < happened);
    });
    put("said", choice.value);
    put("happened", String(happened));
    put("other", String(100 - happened));
    put("times", choice.dataset.times);
    put("between", choice.dataset.between);
    stand.setAttribute("aria-label", choice.dataset.lit);
  }
  all('input[name="said"]').forEach(function (choice) {
    choice.addEventListener("change", function () {
      light(choice);
    });
    // the browser puts back what was chosen when somebody comes back to the page
    if (choice.checked && !choice.defaultChecked) light(choice);
  });

  // «Solo fútbol»: the words of money fall
  var only = d.getElementById("only");
  var button = d.getElementById("only-football");
  function fall() {
    only.classList.toggle("now", button.checked);
  }
  button.addEventListener("change", fall);
  fall();

  // Whoever stays to read goes on to open their account or to sign in, and on a phone with poor data that page took three seconds and a half to
  // show its form: what it is made of - the same for the two ways in - comes while they read, and it opens at once (UX-647). Only once the page
  // is whole and they have moved it, never with data saving or a very slow network, and nobody is asked for anything: they are files.
  var ways = ["pointerdown", "pointermove", "scroll", "keydown"];
  function file(address) {
    return fetch(address, { priority: "low" }).then(function (r) {
      return r.ok ? r.text() : "";
    });
  }
  function ahead() {
    ways.forEach(function (w) {
      removeEventListener(w, ahead);
    });
    var net = navigator.connection || {};
    if (d.readyState !== "complete") return addEventListener("load", ahead, { once: true });
    if (net.saveData || /2g/.test(net.effectiveType || "")) return;
    file("/register")
      .then(function (page) {
        var next = new DOMParser().parseFromString(page, "text/html");
        var parts = next.querySelectorAll('link[rel="modulepreload"], link[rel="stylesheet"]');
        return Promise.all(
          Array.prototype.map.call(parts, function (l) {
            return file(l.getAttribute("href"));
          }),
        );
      })
      .catch(function () {});
  }
  if ("fetch" in window && "DOMParser" in window)
    ways.forEach(function (w) {
      addEventListener(w, ahead, { passive: true });
    });
})();
