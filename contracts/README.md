# Shared contracts

These event names and fields are the integration contract baseline. Services should publish/consume versioned events and remain backward compatible. `OrderCreated`, `InventoryReserved`, `PaymentAuthorized`, `ShipmentCreated`, and `ProductUpdated` are deliberate cross-service change-propagation points. The schemas are starter contracts; refine nested types and enums before production use.
