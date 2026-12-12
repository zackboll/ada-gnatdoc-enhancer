--  A second package that also declares Outcome: a USE of both must not resolve.
package Lib.Other is
   type Outcome is (Yes, No);
end Lib.Other;
