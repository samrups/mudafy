namespace Sample;
public interface IReport
{
    int Build(int count);
}
public partial class Report : IReport
{
    public int Build(int count)
    {
        return Calculate(count);
    }
}
