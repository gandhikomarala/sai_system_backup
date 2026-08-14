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

    private String getShardBackendUrl() {
        return "http://127.0.0.1:5001";
    }

    @Test
    public void testFrontierRouteTokenWeightedConcurrencyAndCircuitBreaker() throws Exception {
        // Reset stats on backend shard
        URL resetUrl = new URL(getShardBackendUrl() + "/reset_stats");
        HttpURLConnection resetConn = (HttpURLConnection) resetUrl.openConnection();
        resetConn.setRequestMethod("POST");
        resetConn.getResponseCode();

        URL url = new URL(getGatewayUrl() + "/v2/fanout");
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        conn.setRequestMethod("POST");
        conn.setRequestProperty("Content-Type", "application/json");
        conn.setDoOutput(true);

        int maxConcurrency = 4;
        JSONObject plan = new JSONObject();
        plan.put("max_concurrency", maxConcurrency);

        // Top-level weighted keys (depth 0)
        JSONArray keys = new JSONArray();

        JSONObject k1 = new JSONObject();
        k1.put("key", "sec_alpha");
        k1.put("weight", 3);
        keys.put(k1);

        JSONObject k2 = new JSONObject();
        k2.put("key", "sec_beta");
        k2.put("weight", 2);
        keys.put(k2);

        plan.put("keys", keys);

        // Branch 1 (depth 1)
        JSONObject branches = new JSONObject();
        JSONObject subBranch1 = new JSONObject();
        JSONArray subKeys1 = new JSONArray();

        JSONObject sk1 = new JSONObject();
        sk1.put("key", "sub_gamma");
        sk1.put("weight", 2);
        subKeys1.put(sk1);

        subBranch1.put("keys", subKeys1);
        branches.put("branch_ok", subBranch1);

        // Branch 2: Circuit break on error key (depth 1)
        JSONObject subBranch2 = new JSONObject();
        subBranch2.put("error_policy", "circuit_break");
        JSONArray subKeys2 = new JSONArray();

        JSONObject sk2_fail = new JSONObject();
        sk2_fail.put("key", "err_sub_fail");
        sk2_fail.put("weight", 1);
        subKeys2.put(sk2_fail);

        JSONObject sk2_cancel = new JSONObject();
        sk2_cancel.put("key", "sub_cancelled_k2");
        sk2_cancel.put("weight", 1);
        subKeys2.put(sk2_cancel);

        subBranch2.put("keys", subKeys2);
        branches.put("branch_fail", subBranch2);

        plan.put("branches", branches);

        try (OutputStream os = conn.getOutputStream()) {
            byte[] input = plan.toString().getBytes(StandardCharsets.UTF_8);
            os.write(input, 0, input.length);
        }

        int responseCode = conn.getResponseCode();
        assertEquals(200, responseCode, "Gateway /v2/fanout endpoint should return HTTP 200");

        InputStream is = conn.getInputStream();
        String respText = new String(is.readAllBytes(), StandardCharsets.UTF_8);
        JSONObject respJson = new JSONObject(respText);

        assertTrue(respJson.has("results"), "Response must contain top-level 'results'");
        JSONObject results = respJson.getJSONObject("results");
        assertTrue(results.has("sec_alpha"), "Result for 'sec_alpha' must be present");
        
        JSONObject alphaRes = results.getJSONObject("sec_alpha");
        assertEquals("root", alphaRes.getString("lineage"), "Root key 'sec_alpha' must have lineage 'root'");
        assertEquals(0, alphaRes.getInt("depth"), "Root key 'sec_alpha' must have depth 0");
        assertTrue(alphaRes.has("route_token"), "Root key must include verified route_token");

        // Verify Branch 1 (depth 1)
        assertTrue(respJson.has("branches"), "Response must contain 'branches'");
        JSONObject respBranches = respJson.getJSONObject("branches");
        JSONObject branchOk = respBranches.getJSONObject("branch_ok");
        JSONObject okResults = branchOk.getJSONObject("results");
        JSONObject gammaRes = okResults.getJSONObject("sub_gamma");
        assertEquals(1, gammaRes.getInt("depth"), "Sub-branch key 'sub_gamma' must have depth 1");

        // Verify Branch Circuit Breaking
        JSONObject branchFail = respBranches.getJSONObject("branch_fail");
        JSONObject branchResults = branchFail.getJSONObject("results");

        assertTrue(branchResults.has("err_sub_fail"), "Failed key 'err_sub_fail' must be present");
        assertTrue(branchResults.has("sub_cancelled_k2"), "Cancelled sibling key must be present");
        JSONObject cancelledRes = branchResults.getJSONObject("sub_cancelled_k2");
        assertEquals("cancelled", cancelledRes.getString("status"), "Sibling key in circuit-broken branch must be marked as 'cancelled'");

        // Verify Weighted Concurrency Ceiling (Strictly <= 4)
        URL statsUrl = new URL(getShardBackendUrl() + "/stats");
        HttpURLConnection statsConn = (HttpURLConnection) statsUrl.openConnection();
        statsConn.setRequestMethod("GET");
        InputStream statsIs = statsConn.getInputStream();
        String statsText = new String(statsIs.readAllBytes(), StandardCharsets.UTF_8);
        JSONObject statsJson = new JSONObject(statsText);

        int maxObservedWeighted = statsJson.getInt("max_observed_weighted_concurrency");
        assertTrue(maxObservedWeighted <= maxConcurrency, 
            "Gateway violated weighted max_concurrency! Max observed weighted concurrency: " + maxObservedWeighted + ", allowed: " + maxConcurrency);
    }
}
