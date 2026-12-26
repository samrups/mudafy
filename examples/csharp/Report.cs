namespace Sample;
public partial class Report
{
    private int Calculate(int count)
    {
        int adjusted = count * 2;
        int total = adjusted + 1;
        return total;
    }

    private int LegacyCalculate(int count)
    {
        int adjusted = count * 2;
        int total = adjusted + 1;
        return total;
    }
}
public class Consumer
{
    private readonly IReport report;
    public Consumer(IReport report) { this.report = report; }
    public int Execute() { return this.report.Build(5); }
}
