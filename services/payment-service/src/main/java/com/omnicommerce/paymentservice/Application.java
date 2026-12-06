package com.omnicommerce.paymentservice;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;
@SpringBootApplication
@RestController
public class Application {
  public static void main(String[] args) { SpringApplication.run(Application.class,args); }
  @GetMapping("/health") public Map<String,Object> health() { return Map.of("service","payment-service","status","UP"); }
  @GetMapping("/api/v1/payment/{id}") public Map<String,Object> get(@PathVariable String id) { return Map.of("service","payment-service","id",id,"status","FOUND"); }
  @PostMapping("/api/v1/payment") public Map<String,Object> create(@RequestBody Map<String,Object> payload) { return Map.of("service","payment-service","accepted",true,"payload",payload); }
  private static void requireRole(Map<String,String> headers, String role) { if (!String.valueOf(headers.get("x-roles")).contains(role)) throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN); }
  @PostMapping("/api/v1/payment/{id}/refund") public Map<String,Object> refund(@PathVariable String id, @RequestHeader Map<String,String> headers) { requireRole(headers, "payments:refund"); return Map.of("paymentId",id,"refunded",true); }
}
