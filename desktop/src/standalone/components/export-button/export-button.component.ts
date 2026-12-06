import { Component, input } from "@angular/core";
import { MatIconButton } from "@angular/material/button";
import { MatIcon } from "@angular/material/icon";
import { MatMenu, MatMenuItem, MatMenuTrigger } from "@angular/material/menu";
import { MatTooltip } from "@angular/material/tooltip";
import { ExportFormat, ReceiptPagedRequestCommand } from "../../../open-api/index";
import { ReceiptExportService } from "../../../services/receipt-export.service";

@Component({
  selector: "app-export-button",
  imports: [
    MatIconButton,
    MatIcon,
    MatMenu,
    MatMenuItem,
    MatMenuTrigger,
    MatTooltip,
  ],
  templateUrl: "./export-button.component.html",
  styleUrl: "./export-button.component.scss"
})
export class ExportButtonComponent {
  public readonly filter = input<ReceiptPagedRequestCommand>();

  public readonly groupId = input<string>();

  protected readonly ExportFormat = ExportFormat;

  constructor(private receiptExportService: ReceiptExportService) {}

  public exportReceipts(format: ExportFormat = ExportFormat.Csv): void {
    if (this.filter() && this.groupId()) {
      this.exportReceiptsByFilter(format);
    }
  }

  private exportReceiptsByFilter(format: ExportFormat): void {
    const filter = this.filter();
    const groupId = this.groupId();
    if (!filter || !groupId) {
      return;
    }

    this.receiptExportService.exportReceiptsFromFilter(groupId, filter, format);
  }
}
