package main
import ("net/http"; "os"; "github.com/gin-gonic/gin")
func main() {
  r := gin.Default()
  r.GET("/health", func(c *gin.Context) { c.JSON(http.StatusOK, gin.H{"service":"search-service","status":"UP"}) })
  r.GET("/api/v1/search/:id", func(c *gin.Context) { c.JSON(http.StatusOK, gin.H{"service":"search-service","id":c.Param("id"),"status":"FOUND","score":1.0}) })
  r.POST("/api/v1/search", func(c *gin.Context) { var body map[string]interface{}; _ = c.ShouldBindJSON(&body); c.JSON(http.StatusAccepted, gin.H{"service":"search-service","accepted":true,"payload":body}) })
  port := os.Getenv("PORT"); if port == "" { port = "8020" }; _ = r.Run(":"+port)
}
