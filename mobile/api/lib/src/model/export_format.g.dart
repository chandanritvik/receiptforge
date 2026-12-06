// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'export_format.dart';

// **************************************************************************
// BuiltValueGenerator
// **************************************************************************

const ExportFormat _$CSV = const ExportFormat._('CSV');
const ExportFormat _$QUICKBOOKS = const ExportFormat._('QUICKBOOKS');
const ExportFormat _$XERO = const ExportFormat._('XERO');
const ExportFormat _$GENERIC = const ExportFormat._('GENERIC');

ExportFormat _$valueOf(String name) {
  switch (name) {
    case 'CSV':
      return _$CSV;
    case 'QUICKBOOKS':
      return _$QUICKBOOKS;
    case 'XERO':
      return _$XERO;
    case 'GENERIC':
      return _$GENERIC;
    default:
      throw ArgumentError(name);
  }
}

final BuiltSet<ExportFormat> _$values =
    BuiltSet<ExportFormat>(const <ExportFormat>[
  _$CSV,
  _$QUICKBOOKS,
  _$XERO,
  _$GENERIC,
]);

class _$ExportFormatMeta {
  const _$ExportFormatMeta();
  ExportFormat get CSV => _$CSV;
  ExportFormat get QUICKBOOKS => _$QUICKBOOKS;
  ExportFormat get XERO => _$XERO;
  ExportFormat get GENERIC => _$GENERIC;
  ExportFormat valueOf(String name) => _$valueOf(name);
  BuiltSet<ExportFormat> get values => _$values;
}

abstract class _$ExportFormatMixin {
  // ignore: non_constant_identifier_names
  _$ExportFormatMeta get ExportFormat => const _$ExportFormatMeta();
}

Serializer<ExportFormat> _$exportFormatSerializer = _$ExportFormatSerializer();

class _$ExportFormatSerializer implements PrimitiveSerializer<ExportFormat> {
  static const Map<String, Object> _toWire = const <String, Object>{
    'CSV': 'CSV',
    'QUICKBOOKS': 'QUICKBOOKS',
    'XERO': 'XERO',
    'GENERIC': 'GENERIC',
  };
  static const Map<Object, String> _fromWire = const <Object, String>{
    'CSV': 'CSV',
    'QUICKBOOKS': 'QUICKBOOKS',
    'XERO': 'XERO',
    'GENERIC': 'GENERIC',
  };

  @override
  final Iterable<Type> types = const <Type>[ExportFormat];
  @override
  final String wireName = 'ExportFormat';

  @override
  Object serialize(Serializers serializers, ExportFormat object,
          {FullType specifiedType = FullType.unspecified}) =>
      _toWire[object.name] ?? object.name;

  @override
  ExportFormat deserialize(Serializers serializers, Object serialized,
          {FullType specifiedType = FullType.unspecified}) =>
      ExportFormat.valueOf(
          _fromWire[serialized] ?? (serialized is String ? serialized : ''));
}

// ignore_for_file: deprecated_member_use_from_same_package,type=lint
