(()=> {
  function setup() {
    const catalog = document.getElementById('exerciseCatalog');
    const search = document.getElementById('exerciseSearch');
    const nav = document.getElementById('categoryNav');
    if (!catalog || !search || !nav) return;

    const sections = [...catalog.querySelectorAll('.catalog-category')];
    sections.forEach((section, index) => {
      const heading = section.querySelector('.catalog-heading');
      if (!heading) return;
      const id = 'catalog-area-' + index;
      section.id = id;
      const link = document.createElement('a');
      link.href = '#' + id;
      link.textContent = heading.childNodes[0]?.textContent?.trim() || heading.textContent.trim();
      nav.appendChild(link);
    });

    const empty = document.getElementById('catalogEmpty');
    const applyFilter = () => {
      const query = search.value.trim().toLocaleLowerCase('cs');
      let visible = 0;
      sections.forEach(section => {
        let count = 0;
        section.querySelectorAll('.exercise-card').forEach(card => {
          const show = !query || card.textContent.toLocaleLowerCase('cs').includes(query);
          card.hidden = !show;
          if (show) count++;
        });
        section.hidden = count === 0;
        const link = nav.querySelector('a[href="#' + section.id + '"]');
        if (link) link.hidden = count === 0;
        visible += count;
      });
      if (empty) empty.hidden = visible !== 0;
    };
    search.addEventListener('input', applyFilter);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', setup, { once: true });
  } else {
    setup();
  }
})();
