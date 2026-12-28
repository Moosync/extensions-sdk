package api

import (
	"encoding/json"
	"strings"

	extensions "github.com/moosync/moosync/types/extensions"
	preferences "github.com/moosync/moosync/types/preferences"
	"google.golang.org/protobuf/types/known/structpb"
)

func IsPrefKey(changedKey, targetKey string) bool {
	if changedKey == targetKey {
		return true
	}
	if prefix, ok := strings.CutSuffix(changedKey, targetKey); ok {
		return strings.HasSuffix(prefix, ":")
	}
	return false
}

func ExtractPrefValue[T any](s *structpb.Struct, targetKey string) (T, bool, error) {
	var zero T
	if s == nil {
		return zero, false, nil
	}
	if v, ok := s.Fields["value"]; ok {
		return DecodePreferenceValue[T](v)
	}
	if v, ok := s.Fields[targetKey]; ok {
		return DecodePreferenceValue[T](v)
	}
	res, err := DecodePreferenceStruct[T](s)
	if err != nil {
		return zero, false, err
	}
	return res, true, nil
}

func GetBoolPref(key string, defaultVal bool) bool {
	if val, ok, err := GetPreference[bool](key); err == nil && ok {
		return val
	}
	return defaultVal
}

func GetTrimmedPref(key string) (string, bool) {
	if val, ok, err := GetPreference[string](key); err == nil && ok {
		trimmed := strings.TrimSpace(val)
		if trimmed != "" {
			return trimmed, true
		}
	}
	return "", false
}

func GetSecureOrPref(key string) (string, bool) {
	if val, ok, err := GetSecure[string](key); err == nil && ok {
		trimmed := strings.TrimSpace(val)
		if trimmed != "" {
			return trimmed, true
		}
	}
	return GetTrimmedPref(key)
}

func TextInputPref(id, title, subtitle string, defaultVal *string) *preferences.PreferenceItem {
	var val *preferences.PreferenceValue
	if defaultVal != nil {
		val = &preferences.PreferenceValue{
			Value: &preferences.PreferenceValue_StringValue{StringValue: *defaultVal},
		}
	}
	return &preferences.PreferenceItem{
		PrefType: preferences.PreferenceType_PREFERENCE_TYPE_TEXT_INPUT_GROUP,
		Id:       id,
		Title:    title,
		Subtitle: subtitle,
		Default:  val,
		Value:    val,
	}
}

func TogglePref(id, title, subtitle string, defaultVal bool) *preferences.PreferenceItem {
	val := &preferences.PreferenceValue{
		Value: &preferences.PreferenceValue_BoolValue{BoolValue: defaultVal},
	}
	return &preferences.PreferenceItem{
		PrefType: preferences.PreferenceType_PREFERENCE_TYPE_TOGGLE_GROUP,
		Id:       id,
		Title:    title,
		Subtitle: subtitle,
		Default:  val,
		Value:    val,
	}
}

func DropdownPref(id, title, subtitle, defaultVal string, options [][2]string) *preferences.PreferenceItem {
	val := &preferences.PreferenceValue{
		Value: &preferences.PreferenceValue_StringValue{StringValue: defaultVal},
	}
	opts := make([]*preferences.PreferenceOption, len(options))
	for i, opt := range options {
		opts[i] = &preferences.PreferenceOption{Id: opt[0], Label: opt[1]}
	}
	return &preferences.PreferenceItem{
		PrefType: preferences.PreferenceType_PREFERENCE_TYPE_DROPDOWN_GROUP,
		Id:       id,
		Title:    title,
		Subtitle: subtitle,
		Default:  val,
		Value:    val,
		Options:  opts,
	}
}

func StatusGroupPref(id, title, subtitle, value string) *preferences.PreferenceItem {
	return &preferences.PreferenceItem{
		PrefType: preferences.PreferenceType_PREFERENCE_TYPE_STATUS_GROUP,
		Id:       id,
		Title:    title,
		Subtitle: subtitle,
		Value: &preferences.PreferenceValue{
			Value: &preferences.PreferenceValue_StringValue{StringValue: value},
		},
	}
}

func unwrapPreferenceValue(val *structpb.Value) *structpb.Value {
	if val == nil {
		return nil
	}
	s := val.GetStructValue()
	if s == nil || len(s.Fields) != 1 {
		return val
	}
	for _, key := range []string{"stringValue", "numberValue", "boolValue"} {
		if inner, ok := s.Fields[key]; ok {
			return unwrapPreferenceValue(inner)
		}
	}
	return val
}

func DecodePreferenceValue[T any](val *structpb.Value) (T, bool, error) {
	var zero T
	val = unwrapPreferenceValue(val)
	if val == nil {
		return zero, false, nil
	}
	if _, isNull := val.Kind.(*structpb.Value_NullValue); isNull {
		return zero, false, nil
	}

	raw, err := val.MarshalJSON()
	if err != nil {
		return zero, false, err
	}

	var result T
	err = json.Unmarshal(raw, &result)
	if err == nil {
		return result, true, nil
	}
	if strVal, ok := val.Kind.(*structpb.Value_StringValue); ok {
		if innerErr := json.Unmarshal([]byte(strVal.StringValue), &result); innerErr == nil {
			return result, true, nil
		}
	}
	return zero, false, err
}

func DecodePreferenceStruct[T any](s *structpb.Struct) (T, error) {
	var zero T
	if s == nil {
		return zero, nil
	}
	raw, err := s.MarshalJSON()
	if err != nil {
		return zero, err
	}
	var result T
	if err := json.Unmarshal(raw, &result); err != nil {
		return zero, err
	}
	return result, nil
}

func EncodePreferenceValue(value any) (*structpb.Value, error) {
	if value == nil {
		return nil, nil
	}
	raw, err := json.Marshal(value)
	if err != nil {
		return nil, err
	}
	if string(raw) == "null" {
		return nil, nil
	}
	protoVal := &structpb.Value{}
	if err := protoVal.UnmarshalJSON(raw); err != nil {
		return nil, err
	}
	return protoVal, nil
}

func GetPreference[T any](key string) (T, bool, error) {
	var zero T
	resp, err := HostGetPreference(&extensions.GetPreferenceRequest{
		Data: &extensions.PreferenceData{Key: key},
	})
	if err != nil {
		return zero, false, err
	}
	if resp == nil || resp.Data == nil {
		return zero, false, nil
	}
	return DecodePreferenceValue[T](resp.Data.Value)
}

func SetPreference(key string, value any) error {
	protoVal, err := EncodePreferenceValue(value)
	if err != nil {
		return err
	}
	_, err = HostSetPreference(&extensions.SetPreferenceRequest{
		Data: &extensions.PreferenceData{
			Key:   key,
			Value: protoVal,
		},
	})
	return err
}

func DeletePreference(key string) error {
	return SetPreference(key, nil)
}

func GetSecure[T any](key string) (T, bool, error) {
	var zero T
	resp, err := HostGetSecure(&extensions.GetSecureRequest{
		Data: &extensions.PreferenceData{Key: key},
	})
	if err != nil {
		return zero, false, err
	}
	if resp == nil || resp.Data == nil {
		return zero, false, nil
	}
	return DecodePreferenceValue[T](resp.Data.Value)
}

func SetSecure(key string, value any) error {
	protoVal, err := EncodePreferenceValue(value)
	if err != nil {
		return err
	}
	_, err = HostSetSecure(&extensions.SetSecureRequest{
		Data: &extensions.PreferenceData{
			Key:   key,
			Value: protoVal,
		},
	})
	return err
}

func DeleteSecure(key string) error {
	return SetSecure(key, nil)
}
