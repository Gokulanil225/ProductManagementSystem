
USE product
GO

ALTER TABLE Person
ADD CONSTRAINT DF_Person_DOB DEFAULT 2000 FOR DOB;
GO

ALTER TABLE Person
ADD CONSTRAINT DF_Person_Gender DEFAULT 'Unknown' FOR Gender;
GO


UPDATE Person SET 
    DOB = COALESCE(DOB, 2000),
    Gender = COALESCE(Gender, 'Unknown')
WHERE DOB IS NULL OR Gender IS NULL;
GO

CREATE TRIGGER trg_ProductPriceCheck
ON Product1
AFTER INSERT, UPDATE
AS
BEGIN
    IF EXISTS (SELECT 1 FROM inserted WHERE Price <= 0)
    BEGIN
        RAISERROR('Product price must be positive', 16, 1);
        ROLLBACK TRANSACTION;
    END
END;
GO

-- 5. Add useful stored procedures
CREATE PROCEDURE sp_GetProductDetails
    @ProductID INT = NULL
AS
BEGIN
    IF @ProductID IS NULL
        SELECT p.ProductID, p.ProductName, p.Price, ps.StockNumber, ps.StoreNoToProductStock
        FROM Product1 p
        JOIN ProductStock ps ON p.ProductID = ps.ProductIDToProductStock;
    ELSE
        SELECT p.ProductID, p.ProductName, p.Price, ps.StockNumber, ps.StoreNoToProductStock
        FROM Product1 p
        JOIN ProductStock ps ON p.ProductID = ps.ProductIDToProductStock
        WHERE p.ProductID = @ProductID;
END;
GO

CREATE PROCEDURE sp_UpdateEmployeeSalary
    @EmployeeID INT,
    @NewSalary INT
AS
BEGIN
    UPDATE Employee SET EmployeeSalary = @NewSalary 
    WHERE EmployeeID = @EmployeeID;
    SELECT 'Salary updated successfully' AS Result;
END;
GO

-- 6. Add inventory management procedure
CREATE PROCEDURE sp_UpdateInventory
    @ProductID INT,
    @QuantityChange INT
AS
BEGIN
    UPDATE ProductStock 
    SET StockNumber = StockNumber + @QuantityChange
    WHERE ProductIDToProductStock = @ProductID;
    
    SELECT 'Inventory updated successfully' AS Result;
END;
GO

-- 7. Add trigger to prevent negative inventory
CREATE TRIGGER trg_NoNegativeInventory
ON ProductStock
AFTER UPDATE
AS
BEGIN
    IF EXISTS (SELECT 1 FROM inserted WHERE StockNumber < 0)
    BEGIN
        RAISERROR('Inventory cannot be negative', 16, 1);
        ROLLBACK TRANSACTION;
    END
END;
GO

-- 8. Add view for product availability
CREATE VIEW vw_ProductAvailability AS
SELECT 
    p.ProductID,
    p.ProductName,
    ps.StockNumber,
    CASE 
        WHEN ps.StockNumber > 0 THEN 'In Stock'
        ELSE 'Out of Stock'
    END AS AvailabilityStatus
FROM Product1 p
JOIN ProductStock ps ON p.ProductID = ps.ProductIDToProductStock;
GO

-- 9. Add procedure to get products by category
CREATE PROCEDURE sp_GetProductsByCategory
    @CategoryName VARCHAR(50)
AS
BEGIN
    SELECT p.ProductID, p.ProductName, p.Price
    FROM Product1 p
    JOIN ProductCategory pc ON p.ProductID = pc.ProductIDToProductCategory
    WHERE 
        (@CategoryName = 'Meat' AND pc.Meat = 1) OR
        (@CategoryName = 'Seafood' AND pc.Seafood = 1) OR
        (@CategoryName = 'Dairy' AND pc.Diary = 1) OR
        (@CategoryName = 'Vegetables' AND pc.Vegetables = 1) OR
        (@CategoryName = 'Fruits' AND pc.Fruits = 1) OR
        (@CategoryName = 'Bakery' AND pc.Bakery = 1) OR
        (@CategoryName = 'Frozen' AND pc.FrozenSection = 1) OR
        (@CategoryName = 'Snacks' AND pc.Snacks = 1);
END;
GO

-- [Rest of your existing SQL schema definitions...]
