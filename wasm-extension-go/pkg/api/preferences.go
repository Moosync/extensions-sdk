package api

import (
	"encoding/json"

	extensions "github.com/moosync/moosync/types/extensions"
	"google.golang.org/protobuf/types/known/structpb"
)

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
