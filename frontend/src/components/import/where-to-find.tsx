export function WhereToFind() {
  return (
    <div className="mt-6 max-w-2xl space-y-5">
      <details className="rounded-md border border-line bg-surface p-5 sm:px-7">
        <summary className="font-bold">Where do I get these files?</summary>
        <ol className="mt-3 list-decimal space-y-1 pl-5">
          <li>Log in to your bank or card website on a computer or phone browser.</li>
          <li>Open the account and look for “Download” or “Export” near the transactions.</li>
          <li>Pick the longest date range you can, and choose CSV or spreadsheet.</li>
          <li>
            If there is no CSV, download the PDFs from “Statements” or “Documents”. A photo or scan
            of a statement will not work.
          </li>
          <li>
            For investments, open your broker’s app, go to your holdings and take a screenshot.
          </li>
        </ol>
      </details>
      <p className="text-sm text-ink-soft">
        CSV is the most reliable. Use CSV or PDF for the same dates, not both, or they will count
        twice. A PDF is read here in your browser. Only its transactions are sent to us, never the
        file, your address or your account number. Screenshots are read here too and stay on your
        device.
      </p>
    </div>
  );
}
