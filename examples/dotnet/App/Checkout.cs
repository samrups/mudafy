using Demo.Core;

namespace Demo.App;

public class Checkout
{
    public decimal PriceOrder(IPrice pricing, decimal amount)
    {
        Order order = new Order(amount);
        return pricing.Calculate(order.Rounded());
    }
}
