export interface PrivacyConfig {
  selectors: string[];
  textPatterns: string[];
  maskColor: string;
}

export const sensitiveSelectors = [
  '[data-private]',
  '[data-sensitive]',
  "input[type='password']",
  "input[type='email']",
  "input[type='tel']",
  "input[autocomplete*='cc-']",
  "input[autocomplete='email']",
  "input[autocomplete*='password']",
  "[name*='password' i]",
  "[name*='email' i]",
  "[name*='card' i]",
  "[id*='password' i]",
  "[id*='email' i]",
  "[id*='card' i]",
];

export function buildPrivacyInitScript(config: PrivacyConfig): string {
  const serialized = JSON.stringify(config);
  return `(() => {
    const config = ${serialized};
    const mark = (element) => {
      if (!(element instanceof HTMLElement)) return;
      element.setAttribute('data-argo-privacy-mask', 'true');
      element.style.setProperty('filter', 'blur(12px)', 'important');
      element.style.setProperty('background', config.maskColor, 'important');
      element.style.setProperty('color', 'transparent', 'important');
      element.style.setProperty('-webkit-text-security', 'disc', 'important');
      element.style.setProperty('caret-color', 'transparent', 'important');
    };
    const apply = () => {
      for (const selector of config.selectors) {
        try { document.querySelectorAll(selector).forEach(mark); } catch {}
      }
      const pattern = new RegExp(config.textPatterns.join('|'), 'i');
      document.querySelectorAll('input, textarea, [contenteditable="true"]').forEach((element) => {
        const signature = ['name', 'id', 'placeholder', 'autocomplete', 'aria-label']
          .map((key) => element.getAttribute(key) || '')
          .join(' ');
        if (pattern.test(signature)) mark(element);
      });
    };
    const start = () => {
      apply();
      new MutationObserver(apply).observe(document.documentElement, {
        childList: true,
        subtree: true,
        attributes: true,
      });
    };
    if (document.documentElement) start();
    else document.addEventListener('DOMContentLoaded', start, { once: true });
  })();`;
}
