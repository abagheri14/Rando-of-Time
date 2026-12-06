// Rando of Time's in-game tests. This mod only ever loads in Longshot's test mode (tools/ingame/run.py): it walks Link
// through the seed's checks (src/driver.ts) and writes what happened to the log, and the tests (test/) read it there.
import log from "longshot/log";
import { start } from "./driver.ts";

log.info("rot loaded");
start();
