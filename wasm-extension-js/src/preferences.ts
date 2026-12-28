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
import {
  PreferenceItem,
  PreferenceOption,
  PreferenceType,
  PreferenceValue,
} from "./protos/preferences_pb.js";

const WRAPPER_KEYS = ["stringValue", "numberValue", "boolValue"] as const;

export function isPrefKey(changedKey: string, targetKey: string): boolean {
  if (changedKey === targetKey) {
    return true;
  }
  return (
    changedKey.endsWith(targetKey) &&
    changedKey.slice(0, changedKey.length - targetKey.length).endsWith(":")
  );
}

export function extractPrefValue<T = unknown>(
  struct: Struct | undefined,
  targetKey: string,
): T | undefined {
  if (!struct) {
    return undefined;
  }
  if (struct.fields.value) {
    return protoValueToJs<T>(struct.fields.value);
  }
  if (struct.fields[targetKey]) {
    return protoValueToJs<T>(struct.fields[targetKey]);
  }
  return protoStructToJs<T>(struct);
}

export async function getBoolPref(key: string, defaultValue: boolean): Promise<boolean> {
  const val = await getPreference<boolean>(key);
  return typeof val === "boolean" ? val : defaultValue;
}

export async function getTrimmedPref(key: string): Promise<string | undefined> {
  const val = await getPreference<string>(key);
  if (typeof val !== "string") {
    return undefined;
  }
  const trimmed = val.trim();
  return trimmed.length > 0 ? trimmed : undefined;
}

export async function getSecureOrPref(key: string): Promise<string | undefined> {
  const secure = await getSecure<string>(key);
  if (typeof secure === "string" && secure.trim().length > 0) {
    return secure.trim();
  }
  return getTrimmedPref(key);
}

export function textInputPref(
  id: string,
  title: string,
  subtitle: string,
  defaultValue?: string,
): PreferenceItem {
  const val =
    defaultValue !== undefined
      ? new PreferenceValue({ value: { case: "stringValue", value: defaultValue } })
      : undefined;
  return new PreferenceItem({
    prefType: PreferenceType.TEXT_INPUT_GROUP,
    id,
    title,
    subtitle,
    default: val,
    value: val,
  });
}

export function togglePref(
  id: string,
  title: string,
  subtitle: string,
  defaultValue: boolean,
): PreferenceItem {
  const val = new PreferenceValue({ value: { case: "boolValue", value: defaultValue } });
  return new PreferenceItem({
    prefType: PreferenceType.TOGGLE_GROUP,
    id,
    title,
    subtitle,
    default: val,
    value: val,
  });
}

export function dropdownPref(
  id: string,
  title: string,
  subtitle: string,
  defaultValue: string,
  options: [string, string][],
): PreferenceItem {
  const val = new PreferenceValue({ value: { case: "stringValue", value: defaultValue } });
  return new PreferenceItem({
    prefType: PreferenceType.DROPDOWN_GROUP,
    id,
    title,
    subtitle,
    default: val,
    value: val,
    options: options.map(([optId, label]) => new PreferenceOption({ id: optId, label })),
  });
}

export function statusGroupPref(
  id: string,
  title: string,
  subtitle: string,
  value: string,
): PreferenceItem {
  return new PreferenceItem({
    prefType: PreferenceType.STATUS_GROUP,
    id,
    title,
    subtitle,
    value: new PreferenceValue({ value: { case: "stringValue", value } }),
  });
}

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
