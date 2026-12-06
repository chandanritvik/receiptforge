import { Injectable } from "@angular/core";
import { take, tap } from "rxjs";
import { ExportFormat, ExportService, ReceiptPagedRequestCommand } from "../open-api/index";
import { RECEIPT_DATE_FILTER_KEYS } from "../constants/receipt-filter-fields.constant";
import { toDateWireFilter } from "../utils/date-wire-filter";
import { downloadFile } from "../utils/file";

@Injectable({
  providedIn: "root"
})
export class ReceiptExportService {

  constructor(
    private exportService: ExportService,
  ) { }

  public exportReceiptsFromFilter(
    groupId: string,
    filter: ReceiptPagedRequestCommand,
    format: ExportFormat = ExportFormat.Csv,
    currency: string = "USD"
  ): void {
    const groupIdInt = Number.parseInt(groupId);
    this.exportService.exportReceiptsForGroup(
      format,
      groupIdInt,
      {
        ...filter,
        // The picked calendar day, not a browser-local instant: see toDateWireFilter.
        filter: toDateWireFilter(filter.filter, RECEIPT_DATE_FILTER_KEYS),
        page: 1,
        pageSize: -1,
      },
      currency
    )
      .pipe(
        take(1),
        tap((blob) => {
          downloadFile(blob, this.filename(format));
        })
      )
      .subscribe();
  }

  public exportReceiptsById(
    receiptIds: number[],
    format: ExportFormat = ExportFormat.Csv,
    currency: string = "USD"
  ): void {
    this.exportService.exportReceiptsById(format, currency, receiptIds)
      .pipe(
        take(1),
        tap((blob) => {
          downloadFile(blob, this.filename(format));
        })
      )
      .subscribe();
  }

  private filename(format: ExportFormat): string {
    switch (format) {
      case ExportFormat.Quickbooks:
        return "receiptforge-quickbooks.csv";
      case ExportFormat.Xero:
        return "receiptforge-xero.csv";
      case ExportFormat.Generic:
        return "receiptforge-journal.csv";
      default:
        return "data.zip";
    }
  }
}
