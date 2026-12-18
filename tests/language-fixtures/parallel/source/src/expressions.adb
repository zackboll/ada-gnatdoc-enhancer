--  SPDX-License-Identifier: Apache-2.0
package body Expressions is

   function Parallel (Value : Integer) return Boolean is (Value > 1);

   function Checked (Value : Integer) return Integer is
   begin
      return Value;
   end Checked;

end Expressions;
