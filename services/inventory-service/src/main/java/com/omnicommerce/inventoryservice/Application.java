package com.omnicommerce.inventoryservice;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;
@SpringBootApplication
@RestController
public class Application {
  public static void main(String[] args) { SpringApplication.run(Application.class,args); }
  @GetMapping("/health") public Map<String,Object> health() { return Map.of("service","inventory-service","status","UP"); }
  @GetMapping("/api/v1/inventory/{id}") public Map<String,Object> get(@PathVariable String id) { return Map.of("service","inventory-service","id",id,"status","FOUND"); }
  @PostMapping("/api/v1/inventory") public Map<String,Object> create(@RequestBody Map<String,Object> payload) { if (!payload.containsKey("idempotencyKey")) throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.UNPROCESSABLE_ENTITY, "idempotencyKey is required"); return Map.of("service","inventory-service","accepted",true,"payload",payload); }
}
