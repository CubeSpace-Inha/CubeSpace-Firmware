'use strict';
window.GuidePhotos = (() => {
  const data = JSON.parse(document.getElementById('guidePhotoData').textContent);
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const byId = id => document.getElementById(id);
  function renderItems(items, target) {
    target.hidden = !items.length;
    if (!items.length) { target.innerHTML = ''; return; }
    target.innerHTML = '<div class="photo-heading"><h3>그림 속 부품의 실제 모습</h3><span>사진을 누르면 확대</span></div>'
      + '<p class="photo-intro">그림 속 이름과 아래 이름을 맞춰 보세요. 사진은 같은 축척이 아닙니다.</p>'
      + '<div class="part-photo-grid">' + items.map(item => {
        const p = data.catalog[item.key], ref = item.ref || p.ref;
        const img = p.file
          ? '<button class="part-photo-button" type="button" data-guide-photo="'+escape(p.id)+'" data-photo-ref="'+escape(ref)+'" data-photo-detail="'+escape(item.detail || '')+'" aria-label="'+escape(ref+' '+p.name)+' 사진 크게 보기"><img src="'+escape(p.file)+'" alt="'+escape(p.model+' · '+p.kind)+'" loading="lazy"><span>사진 확대 ↗</span></button>'
          : '<div class="part-photo-missing">'+escape(p.kind)+'</div>';
        return '<figure class="part-photo-card'+(p.comparison?' is-comparison':'')+'"><figcaption><span class="part-ref">'+escape(ref)+'</span><strong>'+escape(p.name)+'</strong><span class="part-model">'+escape(p.model)+'</span></figcaption>'
          + img + '<span class="photo-kind">'+escape(p.kind)+'</span>'
          + (item.detail?'<p class="photo-detail">'+escape(item.detail)+'</p>':'')
          + '<p class="photo-note">'+escape(p.note)+'</p>'
          + (p.url?'<a class="photo-source" href="'+escape(p.url)+'" target="_blank" rel="noreferrer">'+escape(p.credit || '사진 출처·상품')+' ↗</a>':'') + '</figure>';
      }).join('') + '</div>';
  }
  document.addEventListener('click', e => {
    const button = e.target.closest('[data-guide-photo]');
    if (!button) return;
    const p = data.catalog[button.dataset.guidePhoto];
    if (!p?.file) return;
    byId('partPhotoTitle').textContent = button.dataset.photoRef+' · '+p.name;
    byId('partPhotoKind').textContent = p.kind+' / '+p.model;
    byId('partPhotoImage').src = p.file;
    byId('partPhotoImage').alt = p.model+' · '+p.kind;
    byId('partPhotoNote').textContent = (button.dataset.photoDetail ? button.dataset.photoDetail+' ' : '')+p.note;
    const source = byId('partPhotoSource');
    source.hidden = !p.url;
    if (p.url) { source.href = p.url; source.textContent = (p.credit || '사진 출처·상품')+' ↗'; }
    byId('partPhotoDialog').showModal();
  });
  byId('closePartPhoto').onclick = () => byId('partPhotoDialog').close();
  byId('partPhotoDialog').addEventListener('click', e => {
    if (e.target === byId('partPhotoDialog')) {
      const r = e.target.getBoundingClientRect();
      if(e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom)e.target.close();
    }
  });
  return {
    render: (step, target) => renderItems(data.steps[step.title] || [], target),
    renderKeys: (keys, target) => renderItems(keys.map(key => ({key})), target)
  };
})();
