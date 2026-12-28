package api

import (
	"encoding/json"
	"errors"
	"fmt"

	extensions "github.com/moosync/moosync/types/extensions"
)

type HttpRequest struct {
	URL       string
	Method    string
	Headers   map[string]string
	Body      []byte
	TimeoutMs uint64
}

type HttpResponse struct {
	StatusCode uint32
	StatusText string
	Headers    map[string]string
	Body       []byte
}

type HttpSettledResult struct {
	Response *HttpResponse
	Err      error
}

func (r *HttpResponse) OK() bool {
	return r.StatusCode >= 200 && r.StatusCode < 300
}

func (r *HttpResponse) Text() string {
	return string(r.Body)
}

func (r *HttpResponse) JSON(v any) error {
	return json.Unmarshal(r.Body, v)
}

// BatchHttpRequestSettled executes multiple HTTP requests concurrently on the host
// and returns one settled result per request preserving 1:1 index alignment.
func BatchHttpRequestSettled(requests []HttpRequest) ([]HttpSettledResult, error) {
	if len(requests) == 0 {
		return nil, nil
	}

	protoReqs := make([]*extensions.HttpRequest, len(requests))
	for i, r := range requests {
		method := r.Method
		if method == "" {
			method = "GET"
		}
		var timeout *uint64
		if r.TimeoutMs > 0 {
			timeout = &r.TimeoutMs
		}
		protoReqs[i] = &extensions.HttpRequest{
			Url:       r.URL,
			Method:    method,
			Headers:   r.Headers,
			Body:      r.Body,
			TimeoutMs: timeout,
		}
	}

	respBatch, err := HostBatchHttpRequest(&extensions.BatchHttpRequest{
		Requests: protoReqs,
	})
	if err != nil {
		return nil, err
	}

	if respBatch.Error != nil && *respBatch.Error != "" {
		return nil, errors.New(*respBatch.Error)
	}

	settled := make([]HttpSettledResult, len(respBatch.Responses))
	for i, res := range respBatch.Responses {
		switch r := res.Result.(type) {
		case *extensions.HttpResult_Response:
			if r.Response != nil {
				resp := HttpResponse{
					StatusCode: r.Response.StatusCode,
					StatusText: r.Response.StatusText,
					Headers:    r.Response.Headers,
					Body:       r.Response.Body,
				}
				settled[i] = HttpSettledResult{Response: &resp}
			} else {
				settled[i] = HttpSettledResult{Err: fmt.Errorf("request #%d returned nil response", i)}
			}
		case *extensions.HttpResult_Error:
			settled[i] = HttpSettledResult{Err: fmt.Errorf("request #%d failed: %s", i, r.Error)}
		default:
			settled[i] = HttpSettledResult{Err: fmt.Errorf("request #%d returned empty result", i)}
		}
	}

	return settled, nil
}

func BatchHttpRequestList(requests []HttpRequest) ([]HttpResponse, []error) {
	settled, err := BatchHttpRequestSettled(requests)
	if err != nil {
		return nil, []error{err}
	}
	if len(settled) == 0 {
		return nil, nil
	}

	responses := make([]HttpResponse, len(settled))
	var errs []error
	for i, item := range settled {
		if item.Err != nil {
			errs = append(errs, item.Err)
			continue
		}
		if item.Response != nil {
			responses[i] = *item.Response
		}
	}

	if len(errs) > 0 {
		return nil, errs
	}
	return responses, nil
}

func BatchHttpGet(urls []string, headers map[string]string) ([]HttpResponse, []error) {
	reqs := make([]HttpRequest, len(urls))
	for i, u := range urls {
		reqs[i] = HttpRequest{
			URL:     u,
			Method:  "GET",
			Headers: headers,
		}
	}
	return BatchHttpRequestList(reqs)
}

func DoHttpRequest(req HttpRequest) (HttpResponse, error) {
	resps, errs := BatchHttpRequestList([]HttpRequest{req})
	if len(errs) > 0 {
		return HttpResponse{}, errs[0]
	}
	if len(resps) == 0 {
		return HttpResponse{}, errors.New("host runner returned empty response")
	}
	return resps[0], nil
}

func HttpGet(url string, headers map[string]string) (HttpResponse, error) {
	return DoHttpRequest(HttpRequest{
		URL:     url,
		Method:  "GET",
		Headers: headers,
	})
}
