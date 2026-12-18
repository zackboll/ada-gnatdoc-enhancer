--  SPDX-License-Identifier: Apache-2.0
--  Synthetic declarations that use "some" as an ordinary name.
package Planner is

   --  Largest accepted worker count.
   Max_Workers : constant Integer := 8;

   --  Bounded execution policy.
   type Policy is record
      --  Number of workers.
      Workers : Integer := 0;
      --  Whether the workers overlap.
      Some : Boolean := False;
   end record;

   --  Build a policy for a worker count.
   --  @param Workers Requested workers.
   --  @return The policy.
   function Some (Workers : Integer) return Policy;

   --  Build a policy for a worker count and a limit.
   --  @param Workers Requested workers.
   --  @param Limit Largest accepted count.
   --  @return The policy.
   function Some (Workers : Integer; Limit : Integer) return Policy;

   --  Make an existing policy overlap.
   --  @param Item The policy.
   procedure SOME (Item : in out Policy);

   --  Start work.
   --  @param Some Whether the workers overlap.
   --  @param Workers Requested workers.
   procedure Start (Some : Boolean; Workers : Integer := Max_Workers);

   --  Read the setting.
   --  @param Item The policy.
   --  @return Whether the workers overlap.
   function Is_Some (Item : Policy) return Boolean;

   --  A declaration after all the others.
   procedure Finish;

end Planner;
