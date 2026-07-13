import { defineSegment } from 'videowright';

const coverUrl = new URL('../../assets/og.png', import.meta.url).href;
let host: HTMLElement | undefined;

export default defineSegment({
  id: 'brand-opening',
  advances: [6],
  notes: 'Silent branded opening with the supplied MarketSimulate cover and light ambient music.',

  mount(element) {
    host = element;
    element.innerHTML = `
      <section class="brand-opening">
        <img class="cover" src="${coverUrl}" alt="" />
        <div class="shade"></div>
        <div class="frame-rule"></div>
        <div class="copy">
          <div class="eyebrow">COGNITIVE MARKET ENGINE · TICK BY TICK</div>
          <h1>MarketSimulate</h1>
          <p>市场危机是怎样一步步形成的？</p>
        </div>
        <div class="signal"><span></span><span></span><span></span></div>
      </section>
      <style>
        .brand-opening {
          position: absolute;
          inset: 0;
          overflow: hidden;
          color: var(--color-fg);
          background: var(--color-bg);
          font-family: var(--font-body);
        }
        .cover {
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          object-fit: cover;
          object-position: center;
          filter: saturate(.92) contrast(1.03);
          transform: scale(1.02);
        }
        .shade {
          position: absolute;
          inset: 0;
          background: linear-gradient(90deg, rgba(237,240,232,.98) 0%, rgba(237,240,232,.94) 34%, rgba(237,240,232,.30) 61%, rgba(237,240,232,.08) 100%);
        }
        .frame-rule {
          position: absolute;
          left: 92px;
          top: 108px;
          width: 0;
          height: 4px;
          background: var(--color-accent);
          transform-origin: left center;
        }
        .copy {
          position: absolute;
          left: 92px;
          top: 158px;
          width: 1080px;
        }
        .eyebrow {
          opacity: 0;
          font: 600 22px/1.2 var(--font-mono);
          color: var(--color-accent);
        }
        h1 {
          margin: 28px 0 18px;
          opacity: 0;
          font: 700 116px/1 var(--font-display);
          letter-spacing: 0;
        }
        p {
          margin: 0;
          opacity: 0;
          max-width: 980px;
          font: 600 52px/1.32 var(--font-display);
          letter-spacing: 0;
        }
        .signal {
          position: absolute;
          left: 94px;
          bottom: 94px;
          display: flex;
          gap: 10px;
        }
        .signal span {
          width: 52px;
          height: 8px;
          opacity: 0;
          background: var(--color-accent);
        }
        .signal span:nth-child(2) { background: var(--color-progress); }
        .signal span:nth-child(3) { background: var(--color-risk); }
      </style>
    `;
  },

  async play(ctx) {
    if (!host) throw new Error('brand-opening is not mounted');
    const cover = host.querySelector('.cover') as HTMLElement;
    const rule = host.querySelector('.frame-rule') as HTMLElement;
    const eyebrow = host.querySelector('.eyebrow') as HTMLElement;
    const title = host.querySelector('h1') as HTMLElement;
    const question = host.querySelector('p') as HTMLElement;
    const signals = host.querySelectorAll('.signal span');

    cover.animate([{ transform: 'scale(1.02)' }, { transform: 'scale(1.09)' }], {
      duration: 6000,
      fill: 'forwards',
      easing: 'linear',
    });
    rule.animate([{ width: '0' }, { width: '340px' }], {
      duration: 650,
      delay: 250,
      fill: 'forwards',
      easing: 'cubic-bezier(.2,.8,.2,1)',
    });
    [eyebrow, title, question].forEach((item, index) => {
      item.animate(
        [{ opacity: 0, transform: 'translateY(28px)' }, { opacity: 1, transform: 'translateY(0)' }],
        { duration: 700, delay: 450 + index * 420, fill: 'forwards', easing: 'cubic-bezier(.2,.8,.2,1)' },
      );
    });
    signals.forEach((item, index) => {
      item.animate([{ opacity: 0, transform: 'scaleX(0)' }, { opacity: 1, transform: 'scaleX(1)' }], {
        duration: 420,
        delay: 2100 + index * 180,
        fill: 'forwards',
        easing: 'ease-out',
      });
    });
    await ctx.hold(6000);
  },

  unmount() {
    host = undefined;
  },
});
