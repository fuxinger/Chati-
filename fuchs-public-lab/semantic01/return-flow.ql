import python
import semmle.python.dataflow.new.DataFlow

from DataFlow::ParameterNode p, Return ret
where DataFlow::localFlow(p, DataFlow::exprNode(ret.getValue()))
select ret.getLocation().getStartLine(), p.getLocation().getStartLine()
