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
  @GetMapping("/api/v2/user/{id}") public Map<String,Object> get(@PathVariable String id) { return Map.of("service","user-service","id",id,"status","FOUND"); }
  @PostMapping("/api/v1/user") public Map<String,Object> create(@RequestBody Map<String,Object> payload) { return Map.of("service","user-service","accepted",true,"payload",payload); }
  @PutMapping("/api/v1/user/{id}/name") public Map<String,Object> rename(@PathVariable String id, @RequestBody Map<String,String> body) { String name = body.get("name"); if (name == null || name.length() > 100) throw new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.UNPROCESSABLE_ENTITY, "name must be 1-100 characters"); return Map.of("id",id,"name",name); }
}
