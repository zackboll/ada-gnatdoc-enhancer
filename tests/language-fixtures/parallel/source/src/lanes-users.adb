--  SPDX-License-Identifier: Apache-2.0
package body Lanes.Users is

   use type Lanes.Parallel.Width;

   function Widen (Value : Lanes.Parallel.Width) return Lanes.Parallel.Width is
      package Parallel renames Lanes.Parallel;
   begin
      return Value + Parallel.Count (First => 1);
   end Widen;

end Lanes.Users;
