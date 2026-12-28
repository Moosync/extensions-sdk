import { ListValue, NullValue, Struct, Value } from "@bufbuild/protobuf";
import {
  hostGetPreference,
  hostGetSecure,
  hostSetPreference,
  hostSetSecure,
} from "./generated_api.js";
import {
  GetPreferenceRequest,
  GetSecureRequest,
  PreferenceData,
  SetPreferenceRequest,
  SetSecureRequest,
} from "./protos/extensions_pb.js";

const WRAPPER_KEYS = ["stringValue", "numberValue", "boolValue"] as const;

export function protoValueToJs<T = unknown>(value?: Value): T | undefined {
  if (!value || value.kind.case === undefined || value.kind.case === "nullValue") {
    return undefined;
  }
  switch (value.kind.case) {
    case "boolValue":
    case "numberValue":
    case "stringValue":
      return value.kind.value as T;
    case "listValue":
      return value.kind.value.values.map((item) => protoValueToJs(item)) as T;
    case "structValue": {
      const fields = value.kind.value.fields;
      const keys = Object.keys(fields);
      if (keys.length === 1 && (WRAPPER_KEYS as readonly string[]).includes(keys[0])) {
        return protoValueToJs<T>(fields[keys[0]]);
      }
      return protoStructToJs<T>(value.kind.value);
    }
    default:
      return undefined;
  }
}

export function protoStructToJs<T = Record<string, unknown>>(struct?: Struct): T {
  const result: Record<string, unknown> = {};
  if (!struct) {
    return result as T;
  }
  for (const [key, value] of Object.entries(struct.fields)) {
    result[key] = protoValueToJs(value);
  }
  return result as T;
}

export function jsToProtoValue(value: unknown): Value {
  if (value === null || value === undefined) {
    return new Value({ kind: { case: "nullValue", value: NullValue.NULL_VALUE } });
  }
  if (typeof value === "boolean") {
    return new Value({ kind: { case: "boolValue", value } });
  }
  if (typeof value === "number") {
    return new Value({ kind: { case: "numberValue", value } });
  }
  if (typeof value === "string") {
    return new Value({ kind: { case: "stringValue", value } });
  }
  if (Array.isArray(value)) {
    return new Value({
      kind: {
        case: "listValue",
        value: new ListValue({ values: value.map((item) => jsToProtoValue(item)) }),
      },
    });
  }
  if (typeof value === "object") {
    const fields: Record<string, Value> = {};
    for (const [key, entry] of Object.entries(value as Record<string, unknown>)) {
      if (entry !== undefined) {
        fields[key] = jsToProtoValue(entry);
      }
    }
    return new Value({ kind: { case: "structValue", value: new Struct({ fields }) } });
  }
  return new Value({ kind: { case: "stringValue", value: String(value) } });
}

export async function getPreference<T = unknown>(key: string): Promise<T | undefined> {
  const response = await hostGetPreference(
    new GetPreferenceRequest({
      data: new PreferenceData({ key }),
    }),
  );
  return protoValueToJs<T>(response?.data?.value);
}

export async function setPreference<T = unknown>(
  key: string,
  value: T | null | undefined,
): Promise<void> {
  await hostSetPreference(
    new SetPreferenceRequest({
      data: new PreferenceData({
        key,
        value: value === null || value === undefined ? undefined : jsToProtoValue(value),
      }),
    }),
  );
}

export async function deletePreference(key: string): Promise<void> {
  await setPreference(key, undefined);
}

export async function getSecure<T = unknown>(key: string): Promise<T | undefined> {
  const response = await hostGetSecure(
    new GetSecureRequest({
      data: new PreferenceData({ key }),
    }),
  );
  return protoValueToJs<T>(response?.data?.value);
}

export async function setSecure<T = unknown>(
  key: string,
  value: T | null | undefined,
): Promise<void> {
  await hostSetSecure(
    new SetSecureRequest({
      data: new PreferenceData({
        key,
        value: value === null || value === undefined ? undefined : jsToProtoValue(value),
      }),
    }),
  );
}

export async function deleteSecure(key: string): Promise<void> {
  await setSecure(key, undefined);
}
