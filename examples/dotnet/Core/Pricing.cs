namespace Demo.Core;

public interface IPrice
{
    decimal Calculate(decimal amount);
}

public sealed class Price : IPrice
{
    public decimal Calculate(decimal amount) => amount * 1.05m;
}

public sealed class Order
{
    public Order(decimal total) { Total = total; }
    public decimal Total { get; }
}

public static class OrderExtensions
{
    public static decimal Rounded(this Order order) => decimal.Round(order.Total, 2);
}
