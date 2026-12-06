package com.omnicommerce.pricingservice;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;
@SpringBootApplication
@RestController
public class Application {
  public static void main(String[] args) { SpringApplication.run(Application.class,args); }
  @GetMapping("/health") public Map<String,Object> health() { return Map.of("service","pricing-service","status","UP"); }
  @GetMapping("/api/v1/pricing/{id}") public Map<String,Object> get(@PathVariable String id) { return Map.of("service","pricing-service","id",id,"status","FOUND"); }
  @PostMapping("/api/v1/pricing") public Map<String,Object> create(@RequestBody Map<String,Object> payload) { return Map.of("service","pricing-service","accepted",true,"payload",payload); }
  // Quote for a cart line. amountMinor is in minor units (paise): 10.50 INR -> 1050.
  @GetMapping("/api/v1/pricing/{id}/quote") public Map<String,Object> quote(@PathVariable String id, @RequestParam double price) { double rupees = price; long amountMinor = Math.round(rupees * 100); return Map.of("id",id,"currency","INR","amountMinor",amountMinor); }
}
