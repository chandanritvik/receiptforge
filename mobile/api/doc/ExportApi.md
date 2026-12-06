# openapi.api.ExportApi

## Load the API package
```dart
import 'package:openapi/api.dart';
```

All URIs are relative to */api*

Method | HTTP request | Description
------------- | ------------- | -------------
[**exportReceiptsById**](ExportApi.md#exportreceiptsbyid) | **POST** /export | Exports receipts
[**exportReceiptsForGroup**](ExportApi.md#exportreceiptsforgroup) | **POST** /export/{groupId} | Exports receipts


# **exportReceiptsById**
> Uint8List exportReceiptsById(format, currency, receiptIds)

Exports receipts

This will export individual receipts [SYSTEM USER]. Use format CSV for the original zip archive, or QUICKBOOKS, XERO or GENERIC for an accounting-ready CSV.

### Example
```dart
import 'package:openapi/api.dart';
// TODO Configure API key authorization: apiKeyAuth
//defaultApiClient.getAuthentication<ApiKeyAuth>('apiKeyAuth').apiKey = 'YOUR_API_KEY';
// uncomment below to setup prefix (e.g. Bearer) for API key, if needed
//defaultApiClient.getAuthentication<ApiKeyAuth>('apiKeyAuth').apiKeyPrefix = 'Bearer';

final api = Openapi().getExportApi();
final ExportFormat format = ; // ExportFormat | 
final String currency = currency_example; // String | ISO 4217 code written to accounting formats that have a currency column. Defaults to USD.
final BuiltList<int> receiptIds = ; // BuiltList<int> | 

try {
    final response = api.exportReceiptsById(format, currency, receiptIds);
    print(response);
} catch on DioException (e) {
    print('Exception when calling ExportApi->exportReceiptsById: $e\n');
}
```

### Parameters

Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **format** | [**ExportFormat**](.md)|  | 
 **currency** | **String**| ISO 4217 code written to accounting formats that have a currency column. Defaults to USD. | [optional] [default to 'USD']
 **receiptIds** | [**BuiltList&lt;int&gt;**](int.md)|  | [optional] 

### Return type

[**Uint8List**](Uint8List.md)

### Authorization

[apiKeyAuth](../README.md#apiKeyAuth), [bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: Not defined
 - **Accept**: application/octet-stream, application/json

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

# **exportReceiptsForGroup**
> Uint8List exportReceiptsForGroup(format, groupId, receiptPagedRequestCommand, currency)

Exports receipts

This will export all receipts that belong to a group based on a filter [SYSTEM USER]. Use format CSV for the original zip archive, or QUICKBOOKS, XERO or GENERIC for an accounting-ready CSV.

### Example
```dart
import 'package:openapi/api.dart';
// TODO Configure API key authorization: apiKeyAuth
//defaultApiClient.getAuthentication<ApiKeyAuth>('apiKeyAuth').apiKey = 'YOUR_API_KEY';
// uncomment below to setup prefix (e.g. Bearer) for API key, if needed
//defaultApiClient.getAuthentication<ApiKeyAuth>('apiKeyAuth').apiKeyPrefix = 'Bearer';

final api = Openapi().getExportApi();
final ExportFormat format = ; // ExportFormat | 
final int groupId = 56; // int | Get all receipts that belong to groupId
final ReceiptPagedRequestCommand receiptPagedRequestCommand = ; // ReceiptPagedRequestCommand | 
final String currency = currency_example; // String | ISO 4217 code written to accounting formats that have a currency column. Defaults to USD.

try {
    final response = api.exportReceiptsForGroup(format, groupId, receiptPagedRequestCommand, currency);
    print(response);
} catch on DioException (e) {
    print('Exception when calling ExportApi->exportReceiptsForGroup: $e\n');
}
```

### Parameters

Name | Type | Description  | Notes
------------- | ------------- | ------------- | -------------
 **format** | [**ExportFormat**](.md)|  | 
 **groupId** | **int**| Get all receipts that belong to groupId | 
 **receiptPagedRequestCommand** | [**ReceiptPagedRequestCommand**](ReceiptPagedRequestCommand.md)|  | 
 **currency** | **String**| ISO 4217 code written to accounting formats that have a currency column. Defaults to USD. | [optional] [default to 'USD']

### Return type

[**Uint8List**](Uint8List.md)

### Authorization

[apiKeyAuth](../README.md#apiKeyAuth), [bearerAuth](../README.md#bearerAuth)

### HTTP request headers

 - **Content-Type**: application/json
 - **Accept**: application/octet-stream, application/json

[[Back to top]](#) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to Model list]](../README.md#documentation-for-models) [[Back to README]](../README.md)

