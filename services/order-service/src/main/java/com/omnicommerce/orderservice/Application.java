package com.omnicommerce.orderservice;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;
@SpringBootApplication
@RestController
public class Application {
  public static void main(String[] args) { SpringApplication.run(Application.class,args); }
  @GetMapping("/health") public Map<String,Object> health() { return Map.of("service","order-service","status","UP"); }
  @GetMapping("/api/v1/order/{id}") public Map<String,Object> get(@PathVariable String id) { return Map.of("service","order-service","id",id,"status","FOUND"); }
  @PostMapping("/api/v1/order") public Map<String,Object> create(@RequestBody Map<String,Object> payload) { return Map.of("service","order-service","accepted",true,"payload",payload); }
  // Status published on OrderCreated once payment is captured; consumers start fulfilment on it.
  static final String STATUS_PAID = "PAID";
  @PostMapping("/api/v1/order/{id}/paid") public Map<String,Object> paid(@PathVariable String id) { return Map.of("event","OrderCreated","orderId",id,"status",STATUS_PAID); }
}

// pricing-service response field: state (was status)
