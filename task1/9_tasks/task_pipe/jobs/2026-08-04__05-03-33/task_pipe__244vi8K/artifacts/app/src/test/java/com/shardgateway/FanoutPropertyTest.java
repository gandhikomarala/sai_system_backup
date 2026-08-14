package com.shardgateway;

import org.junit.jupiter.api.Test;
import org.json.JSONObject;
import org.json.JSONArray;

import java.io.OutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

public class FanoutPropertyTest {

    private String getGatewayUrl() {
        String url = System.getenv("GATEWAY_URL");
        return (url != null && !url.isEmpty()) ? url : "http://127.0.0.1:5000";
    }

    @Test
    public void testFanoutEndpointImplementation() throws Exception {
        URL url = new URL(getGatewayUrl() + "/v2/fanout");
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        conn.setRequestMethod("POST");
        conn.setRequestProperty("Content-Type", "application/json");
        conn.setDoOutput(true);

        JSONObject plan = new JSONObject();
        plan.put("max_concurrency", 2);
        
        JSONArray keys = new JSONArray();
        keys.put("key1");
        keys.put("key2");
        keys.put("err_key3");
        plan.put("keys", keys);

        try (OutputStream os = conn.getOutputStream()) {
            byte[] input = plan.toString().getBytes(StandardCharsets.UTF_8);
            os.write(input, 0, input.length);
        }

        int responseCode = conn.getResponseCode();
        assertEquals(200, responseCode, "Gateway /v2/fanout endpoint should return HTTP 200");

        InputStream is = conn.getInputStream();
        String respText = new String(is.readAllBytes(), StandardCharsets.UTF_8);
        JSONObject respJson = new JSONObject(respText);

        assertTrue(respJson.has("results"), "Response must contain 'results' object");
        JSONObject results = respJson.getJSONObject("results");

        assertTrue(results.has("key1"), "Result for key1 must be present");
        assertTrue(results.has("key2"), "Result for key2 must be present");
        assertTrue(results.has("err_key3"), "Error result for err_key3 must be present");

        JSONObject errVal = results.getJSONObject("err_key3");
        assertTrue(errVal.has("error"), "Failed key must contain error metadata");
    }
}
