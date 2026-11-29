const path = require('node:path');
const root = path.resolve(__dirname, '../..');
module.exports = {
  root,
  etc: (...parts) => path.join(root, 'etc', ...parts),
  share: (...parts) => path.join(root, 'share/yhwh', ...parts),
  output: (...parts) => path.join(root, 'var/tmp/yhwh', ...parts),
  completion: shell => path.join(root, 'lib', shell, 'completions', 'yhwh.' + shell),
};
