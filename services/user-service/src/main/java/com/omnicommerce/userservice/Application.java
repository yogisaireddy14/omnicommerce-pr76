package com.omnicommerce.userservice;
import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.*;
@SpringBootApplication
@RestController
public class Application {
  public static void main(String[] args) { SpringApplication.run(Application.class,args); }
  @GetMapping("/health") public Map<String,Object> health() { return Map.of("service","user-service","status","UP"); }
  @GetMapping("/api/v1/user/{id}") public Map<String,Object> get(@PathVariable String id) { return Map.of("service","user-service","id",id,"status","FOUND"); }
  @PostMapping("/api/v1/user") public Map<String,Object> create(@RequestBody Map<String,Object> payload) { return Map.of("service","user-service","accepted",true,"payload",payload); }
}
