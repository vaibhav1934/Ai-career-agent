export default class SafeReporter {
  counts = { passed: 0, failed: 0, skipped: 0, timedOut: 0, interrupted: 0 };

  onTestEnd(test, result) {
    this.counts[result.status] += 1;
    console.log(`${result.status.toUpperCase()}: ${test.title}`);
    for (const error of result.errors) {
      const location = error.stack?.match(/tests[\\/]browser[\\/][\w.-]+\.mjs:\d+:\d+/);
      const operation = error.message?.match(/^(?:Error: )?([\w.]+):/)?.[1];
      if (operation || location) {
        console.error(`Failure context: ${operation ?? "assertion"} ${location?.[0] ?? ""}`.trim());
      }
    }
  }

  onError() {
    console.error("Browser runner error; details withheld to avoid leaking authentication data.");
  }

  onEnd(result) {
    console.log(`Browser suite: ${result.status}; ${this.counts.passed} passed, ${this.counts.failed + this.counts.timedOut} failed, ${this.counts.skipped} skipped.`);
  }
}
