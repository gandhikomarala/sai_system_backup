import { parseArgs } from "./utils/args.js";
import { readJson } from "./io/readJson.js";
import { writeJson } from "./io/writeJson.js";
import { auditNetworkPolicies } from "./netpol/auditNetworkPolicies.js";
const args = parseArgs(process.argv.slice(2));
if (!args.inventory || !args.policies || !args.expectations || !args.output) {
  console.error("Usage: node src/cli.js --inventory inventory.json --policies policies.json --expectations expectations.json --output report.json");
  process.exit(2);
}
writeJson(args.output, auditNetworkPolicies(readJson(args.inventory), readJson(args.policies), readJson(args.expectations)));
