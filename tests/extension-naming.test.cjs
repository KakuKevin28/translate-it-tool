// 校验扩展里的命名逻辑：node tests/extension-naming.test.cjs
// naming.mjs 是 ESM；Node 22+ 的 require(esm) 能直接拿到命名空间
const { normalize } = require("../extension/naming.mjs");

const cases = [
  ["User login page", "user-login-page"],
  ["The quick brown fox", "quick-brown-fox"],
  ["to do list", "to-do-list"],
  ["User,, __login--page!!", "user-login-page"],
  ["2024 report", "n-2024-report"],
  ["userLoginPage", "user-login-page"]
];

let failed = 0;
for (const [input, want] of cases) {
  const got = normalize(input);
  if (got !== want) {
    failed++;
    console.log(`FAIL ${JSON.stringify(input)} -> ${got}, want ${want}`);
  }
}
const long = normalize("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda");
if (long.length > 50 || long.endsWith("-")) {
  failed++;
  console.log(`FAIL truncation: ${long} (${long.length})`);
}
console.log(failed ? `${failed} 条失败` : `全部通过（${cases.length + 1} 条）`);
process.exit(failed ? 1 : 0);