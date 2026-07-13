import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { buildPrivacyInitScript, sensitiveSelectors } from '../demo/privacy.ts';

describe('privacy masking', () => {
  it('covers credentials, contact details, payment fields, and explicit private markers', () => {
    const joined = sensitiveSelectors.join(' ');
    assert.match(joined, /password/);
    assert.match(joined, /email/);
    assert.match(joined, /tel/);
    assert.match(joined, /cc-/);
    assert.match(joined, /data-private/);
    assert.match(joined, /data-sensitive/);
  });

  it('installs a mutation observer before recording so dynamic fields stay masked', () => {
    const script = buildPrivacyInitScript({
      selectors: sensitiveSelectors,
      textPatterns: ['email', 'phone', 'credit-card', 'api-key', 'token'],
      maskColor: '#13242d',
    });

    assert.match(script, /MutationObserver/);
    assert.match(script, /-webkit-text-security/);
    assert.match(script, /data-argo-privacy-mask/);
  });
});
