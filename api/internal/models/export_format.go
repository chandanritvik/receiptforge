package models

import (
	"errors"
	"strings"
)

// ExportFormat identifies the download produced by the export endpoints.
type ExportFormat string

const (
	// EXPORT_CSV is the original ReceiptForge archive: a zip containing
	// receipts.csv and items.csv.
	EXPORT_CSV ExportFormat = "CSV"
	// EXPORT_QUICKBOOKS is a QuickBooks Online expense-import CSV.
	EXPORT_QUICKBOOKS ExportFormat = "QUICKBOOKS"
	// EXPORT_XERO is a Xero bills-import CSV.
	EXPORT_XERO ExportFormat = "XERO"
	// EXPORT_GENERIC is a vendor-neutral accounting journal CSV.
	EXPORT_GENERIC ExportFormat = "GENERIC"
)

// IsCSVArchive reports whether the format is the original zip archive.
func (format ExportFormat) IsCSVArchive() bool {
	return format == "" || format == EXPORT_CSV
}

// ParseExportFormat converts a query-string value into a known format. The
// legacy CSV value and an empty value both select the original zip archive.
func ParseExportFormat(value string) (ExportFormat, error) {
	switch strings.ToUpper(strings.TrimSpace(value)) {
	case "", "CSV":
		return EXPORT_CSV, nil
	case "QUICKBOOKS", "QBO", "QUICKBOOKS_ONLINE":
		return EXPORT_QUICKBOOKS, nil
	case "XERO":
		return EXPORT_XERO, nil
	case "GENERIC", "JOURNAL":
		return EXPORT_GENERIC, nil
	}

	return "", errors.New("unsupported export format: " + value)
}
