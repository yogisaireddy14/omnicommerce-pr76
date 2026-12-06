package main
import ("net/http"; "os"; "github.com/gin-gonic/gin")
func main() {
  r := gin.Default()
  r.GET("/health", func(c *gin.Context) { c.JSON(http.StatusOK, gin.H{"service":"shipping-service","status":"UP"}) })
  r.GET("/api/v1/shipping/:id", func(c *gin.Context) { c.JSON(http.StatusOK, gin.H{"service":"shipping-service","id":c.Param("id"),"status":"FOUND"}) })
  r.POST("/api/v1/shipping", func(c *gin.Context) { var body map[string]interface{}; _ = c.ShouldBindJSON(&body); c.JSON(http.StatusAccepted, gin.H{"service":"shipping-service","accepted":true,"payload":body}) })
  // OrderCreated consumer: only paid orders are shipped.
  r.POST("/events/order-created", func(c *gin.Context) { var evt map[string]interface{}; _ = c.ShouldBindJSON(&evt); if evt["status"] == "PAID" { c.JSON(http.StatusAccepted, gin.H{"shipment":"created"}); return }; c.JSON(http.StatusOK, gin.H{"shipment":"skipped"}) })
  port := os.Getenv("PORT"); if port == "" { port = "8020" }; _ = r.Run(":"+port)
}
