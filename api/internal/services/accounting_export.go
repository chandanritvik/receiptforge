package services

import (
	"fmt"
	"strings"
	"time"

	"github.com/shopspring/decimal"

	"receipt-wrangler/api/internal/models"
	"receipt-wrangler/api/internal/reporting/render"
	"receipt-wrangler/api/internal/repositories"
)

// AccountingExportOptions carries per-download settings that are not stored on
// a receipt. A single export normally targets one ledger and one currency.
type AccountingExportOptions struct {
	// Currency is the ISO 4217 code written to formats that have a currency
	// column. Defaults to USD.
	Currency string
	// Location is the app time zone used for the download timestamp in the
	// filename. Nil falls back to the app location (UTC on error).
	Location *time.Location
}

// AccountingExportService turns receipts into the CSV shapes that common
// accounting packages import.
type AccountingExportService struct {
	CsvService
}

// NewAccountingExportService builds the service with the shared CSV writer.
func NewAccountingExportService() AccountingExportService {
	return AccountingExportService{CsvService: NewCsvService()}
}

// Build renders receipts in the requested format and returns the CSV bytes and
// a suggested filename. EXPORT_CSV is handled by ReceiptCsvService (it returns
// a zip), so passing it here is a programming error.
func (service AccountingExportService) Build(
	format models.ExportFormat,
	receipts []models.Receipt,
	options AccountingExportOptions,
) ([]byte, string, error) {
	currency := strings.ToUpper(strings.TrimSpace(options.Currency))
	if currency == "" {
		currency = "USD"
	}
	if len(currency) != 3 {
		return nil, "", fmt.Errorf("currency must be a three-letter ISO 4217 code, got %q", options.Currency)
	}

	location := options.Location
	if location == nil {
		location = repositories.GetAppLocation()
	}

	switch format {
	case models.EXPORT_QUICKBOOKS:
		return service.buildQuickBooks(receipts, currency, location)
	case models.EXPORT_XERO:
		return service.buildXero(receipts, currency, location)
	case models.EXPORT_GENERIC:
		return service.buildGeneric(receipts, currency, location)
	}

	return nil, "", fmt.Errorf("unsupported accounting export format: %s", format)
}

// buildQuickBooks renders the columns QuickBooks Online expects when importing
// expenses. The account is deliberately left as "Uncategorized Expense"; the
// user maps it during the import wizard.
func (service AccountingExportService) buildQuickBooks(receipts []models.Receipt, currency string, location *time.Location) ([]byte, string, error) {
	headers := []string{
		"Date", "Description", "Amount", "Account", "Class", "Location",
		"Customer", "Billable", "Tax", "Tax Code", "Memo",
	}

	rows := make([][]string, 0, len(receipts))
	for _, receipt := range receipts {
		rows = append(rows, []string{
			receipt.Date.UTC().Format("01/02/2006"),
			render.SanitizeCSVField(service.description(receipt)),
			receipt.Amount.StringFixed(2),
			"Uncategorized Expense",
			"",
			"",
			"",
			"",
			receipt.Tax.StringFixed(2),
			"",
			render.SanitizeCSVField(service.memo(receipt, currency)),
		})
	}

	buffer, err := service.CsvService.BuildCsv(headers, rows)
	if err != nil {
		return nil, "", err
	}
	return buffer.Bytes(), service.filename("quickbooks", location), nil
}

// buildXero renders the columns Xero's bills importer accepts. AccountCode 400
// is Xero's default "General Expenses" account; TaxType is NONE when no tax was
// captured. UnitAmount is the net amount, because Xero expects the tax as a
// separate TaxAmount column.
func (service AccountingExportService) buildXero(receipts []models.Receipt, currency string, location *time.Location) ([]byte, string, error) {
	headers := []string{
		"ContactName", "InvoiceNumber", "InvoiceDate", "DueDate", "Description",
		"Quantity", "UnitAmount", "AccountCode", "TaxType", "TaxAmount", "Currency",
	}

	rows := make([][]string, 0, len(receipts))
	for _, receipt := range receipts {
		taxType := "NONE"
		if receipt.Tax.GreaterThan(decimal.Zero) {
			taxType = "Tax on Purchases"
		}
		net := receipt.Amount.Sub(receipt.Tax)
		date := receipt.Date.UTC().Format("2006-01-02")

		rows = append(rows, []string{
			render.SanitizeCSVField(service.vendor(receipt)),
			fmt.Sprintf("RF-%d", receipt.ID),
			date,
			date,
			render.SanitizeCSVField(service.description(receipt)),
			"1",
			net.StringFixed(2),
			"400",
			taxType,
			receipt.Tax.StringFixed(2),
			currency,
		})
	}

	buffer, err := service.CsvService.BuildCsv(headers, rows)
	if err != nil {
		return nil, "", err
	}
	return buffer.Bytes(), service.filename("xero", location), nil
}

// buildGeneric renders a vendor-neutral journal that most accounting tools can
// map, and that is readable in a spreadsheet without any import wizard.
func (service AccountingExportService) buildGeneric(receipts []models.Receipt, currency string, location *time.Location) ([]byte, string, error) {
	headers := []string{
		"Date", "Reference", "Vendor", "Description", "Amount", "Tax",
		"Currency", "Category", "Tags", "PaidBy", "Status", "GroupId",
	}

	rows := make([][]string, 0, len(receipts))
	for _, receipt := range receipts {
		rows = append(rows, []string{
			receipt.Date.UTC().Format("2006-01-02"),
			fmt.Sprintf("RF-%d", receipt.ID),
			render.SanitizeCSVField(service.vendor(receipt)),
			render.SanitizeCSVField(service.description(receipt)),
			receipt.Amount.StringFixed(2),
			receipt.Tax.StringFixed(2),
			currency,
			render.SanitizeCSVField(service.categoryString(receipt)),
			render.SanitizeCSVField(service.tagString(receipt)),
			render.SanitizeCSVField(receipt.PaidByUser.DisplayName),
			string(receipt.Status),
			fmt.Sprintf("%d", receipt.GroupId),
		})
	}

	buffer, err := service.CsvService.BuildCsv(headers, rows)
	if err != nil {
		return nil, "", err
	}
	return buffer.Bytes(), service.filename("journal", location), nil
}

func (service AccountingExportService) vendor(receipt models.Receipt) string {
	if strings.TrimSpace(receipt.Name) != "" {
		return receipt.Name
	}
	return "Unknown vendor"
}

func (service AccountingExportService) description(receipt models.Receipt) string {
	description := receipt.Name
	if description == "" {
		description = "Receipt"
	}
	if len(receipt.ReceiptItems) > 0 {
		description = fmt.Sprintf("%s (%d items)", description, len(receipt.ReceiptItems))
	}
	return description
}

func (service AccountingExportService) memo(receipt models.Receipt, currency string) string {
	parts := []string{fmt.Sprintf("ReceiptForge #%d", receipt.ID)}
	if category := service.categoryString(receipt); category != "" {
		parts = append(parts, "Categories: "+category)
	}
	if tags := service.tagString(receipt); tags != "" {
		parts = append(parts, "Tags: "+tags)
	}
	if currency != "" && currency != "USD" {
		parts = append(parts, "Currency: "+currency)
	}
	return strings.Join(parts, "; ")
}

func (service AccountingExportService) categoryString(receipt models.Receipt) string {
	names := make([]string, 0, len(receipt.Categories))
	for _, category := range receipt.Categories {
		names = append(names, category.Name)
	}
	return strings.Join(names, ", ")
}

func (service AccountingExportService) tagString(receipt models.Receipt) string {
	names := make([]string, 0, len(receipt.Tags))
	for _, tag := range receipt.Tags {
		names = append(names, tag.Name)
	}
	return strings.Join(names, ", ")
}

func (service AccountingExportService) filename(prefix string, location *time.Location) string {
	return fmt.Sprintf("receiptforge-%s-%s.csv", prefix, time.Now().In(location).Format("20060102"))
}
