import { access, writeFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const projectRoot = fileURLToPath(new URL('../', import.meta.url));
const sourceIndex = path.join(projectRoot, 'node_modules', 'videowright', 'src', 'index.js');

try {
  await access(sourceIndex, constants.F_OK);
} catch {
  await writeFile(
    sourceIndex,
    "// Compatibility shim for videowright@0.1.1's missing published src/index.js.\nexport * from '../dist/index.js';\n",
  );
  process.stdout.write('Patched videowright@0.1.1 missing src/index.js\n');
}
